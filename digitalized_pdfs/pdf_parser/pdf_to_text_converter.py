import io
import re
import json
import pdfplumber
import pdfplumber.page
import pdfplumber.table
from decimal import Decimal
from .post_processor import PostProcessor
from typing import Dict, List, Union, Tuple, Optional
from digitalized_pdfs.table_searcher_by_coords import proccess_non_table_section


################################################################################################


def are_chars_in_same_row(prev_char: dict, curr_char: dict, y_tolerance: float) -> bool:
    return (curr_char['top'] < prev_char['bottom']) \
           or ((curr_char['top'] - prev_char['top']) < y_tolerance)


def group_chars_by_row(chars: List[dict]) -> List[List[dict]]:
    avg_char_height = sum(map(lambda word: word['bottom'] - word['top'], chars)) / len(chars)
    y_tolerance = avg_char_height / 3
    chars_by_row = []
    chars_idx = 0
    while chars_idx < len(chars):
        curr_row_chars = []
        prev_char = None
        while (chars_idx < len(chars)) \
                and ((not prev_char) or are_chars_in_same_row(prev_char, chars[chars_idx], y_tolerance)):
            curr_row_chars.append(chars[chars_idx])
            prev_char = chars[chars_idx]
            chars_idx += 1
        chars_by_row.append(curr_row_chars)
    return chars_by_row


def search_text_in_char_list(text: str, chars: List[dict]) -> List[Optional[List[dict]]]:
    matched_chars = []
    char_idx = 0
    while char_idx < len(chars):
        visited_chars = []
        text_idx = 0
        tmp_char_idx = char_idx
        while (tmp_char_idx < len(chars)) \
                and (text_idx < len(text)) \
                and ((fixed_char := PdfToTextConverter.resolve_cid_chars(chars[tmp_char_idx]['text'])).lower() == text[text_idx].lower()):
            chars[tmp_char_idx]['text'] = fixed_char
            visited_chars.append(chars[tmp_char_idx])
            tmp_char_idx += 1
            text_idx += 1
        char_idx += 1
        if text_idx == len(text):
            matched_chars.append(visited_chars)
            return matched_chars
    return matched_chars


def search_text_in_char_list_by_row_begining(text: str, chars: List[dict]) -> List[Optional[List[dict]]]:
    matched_chars = []
    chars_by_row = group_chars_by_row(chars)
    for chars_row in chars_by_row:
        if text.lower() == ''.join(map(lambda char: char['text'], chars_row[:len(text)])).lower():
            matched_chars.append(chars_row[:len(text)])
            return matched_chars
    return matched_chars


def search_texts_in_char_list(texts_to_search: List[str], chars: List[dict]) -> List[Optional[List[dict]]]:
    texts_chars = []
    for text in texts_to_search:
        if text[0] == '^':
            if text_chars := search_text_in_char_list_by_row_begining(text[1:], chars):
                texts_chars.extend(text_chars)
        else:
            if text_chars := search_text_in_char_list(text, chars):
                texts_chars.extend(text_chars)
    return texts_chars


def search_sections_boundaries(
        section_id_to_starter_chars: Dict[str, List[dict]], stoppers_chars: List[List[dict]], page_chars: List[dict]
) -> Optional[Dict[str, Tuple[Decimal, Decimal]]]:
    section_id_to_boundaries = None
    section_id_to_starter_limit = {}
    stoppers_limit = []
    if section_id_to_starter_chars:
        for section_id, chars in section_id_to_starter_chars.items():
            section_id_to_starter_limit[section_id] = min(chars, key=lambda char: char['top'])['top']
        stoppers_limit = [max(page_chars, key=lambda char: char['bottom'])['bottom']]
    if stoppers_chars:
        stoppers_limit = [
            min(stopper_chars, key=lambda char: char['top'])['top']
            for stopper_chars in stoppers_chars
        ] + stoppers_limit
    if section_id_to_starter_chars:
        section_id_to_boundaries = {}
        for section_id, starter_limit in section_id_to_starter_limit.items():
            stopper_limit = min(filter(
                lambda v: v > starter_limit, [*section_id_to_starter_limit.values(), *stoppers_limit]
            ))
            section_id_to_boundaries[section_id] = (starter_limit, stopper_limit)
    return section_id_to_boundaries


def link_section_id_to_starter_chars(
        starter_to_section_id: dict, starters_chars: List[Optional[List[dict]]]
) -> Dict[str, List[dict]]:
    section_id_to_starter_chars = {}
    for starter_chars in starters_chars:
        starter_text = ''.join(map(lambda char: char['text'], starter_chars)).lower()
        section_id = starter_to_section_id.get(starter_text) or starter_to_section_id.get(f'^{starter_text}')
        section_id_to_starter_chars[section_id] = starter_chars
    return section_id_to_starter_chars


def search_sections_boundaries_by_page(
        page_number_to_chars: Dict[int, List[dict]], starter_to_section_id: Dict[str, str], stoppers: List[str]
) -> Dict[int, Dict[str, Tuple[Decimal, Decimal]]]:
    page_number_to_sections_boundaries = {}
    for page_number, chars in page_number_to_chars.items():
        starters_chars = search_texts_in_char_list(list(starter_to_section_id.keys()), chars)
        stoppers_chars = search_texts_in_char_list(stoppers, chars)
        section_id_to_starter_chars = link_section_id_to_starter_chars(starter_to_section_id, starters_chars)
        section_id_to_boundaries = search_sections_boundaries(section_id_to_starter_chars, stoppers_chars, chars)
        if section_id_to_boundaries:
            page_number_to_sections_boundaries[page_number] = section_id_to_boundaries
    return page_number_to_sections_boundaries

################################################################################################




class PageSplitter:
    @staticmethod
    def mix_all_pages_in_one(pdf, *args):
        all_chars = []
        offset = 0
        for page in pdf.pages:
            for char in page.chars:
                char['top'] += offset
                char['bottom'] += offset
                all_chars.append(char)
            offset += page.height
        all_words = []
        for page in pdf.pages:
            for word in page.extract_words(x_tolerance=1, y_tolerance=0.8):
                all_words.append(word)
        return [(None, all_chars, all_words, max([page.width for page in pdf.pages]))]

    @classmethod
    def divide_by_sections(cls, pdf, starter_to_section_info: Dict[str, str], stoppers: List[str]):
        starter_to_section_idx = {k: v['idx'] for k, v in starter_to_section_info.items()}
        section_chars_words_triplets = cls.mix_all_pages_in_one(pdf)
        _, chars, words, _ = section_chars_words_triplets[0]
        page_number_to_chars = {1: chars}
        page_number_to_section_boundaries = search_sections_boundaries_by_page(
            page_number_to_chars, starter_to_section_idx, stoppers
        )
        last_char = max(chars, key=lambda char: char['bottom'])
        last_word = max(words, key=lambda word: word['bottom'])
        last_bottom = max([last_char, last_word], key=lambda item: item['bottom'])['bottom']
        for page, section_to_boundaries in sorted(page_number_to_section_boundaries.items(), key=lambda item: item[0]):
            first_section = min(section_to_boundaries.values(), key=lambda t: t[0])
            last_section = max(section_to_boundaries.values(), key=lambda t: t[1])
            if first_section[0] > 0:
                section_to_boundaries['prev'] = (0, first_section[0])
            if last_section[1] < last_bottom:
                section_to_boundaries['post'] = (last_section[1], last_bottom)
            for section_id, (top, bottom) in sorted(section_to_boundaries.items(), key=lambda item: item[1]):
                section_chars = [char for char in chars if (char['top'] >= top) and (char['bottom'] <= bottom)]
                section_words = [word for word in words if (word['top'] >= top) and (word['bottom'] <= bottom)]
                yield section_id, section_chars, section_words, (bottom - top)

    @staticmethod
    def default_page_splitter(pdf, *args):
        for page in pdf.pages:
            yield None, page.chars, page.extract_words(x_tolerance=1, y_tolerance=0.8), page.width


class PdfToTextConverter:

    __bank_name_to_page_splitter = {
        'abanca': PageSplitter.mix_all_pages_in_one,
        # 'bankinter': PageSplitter.mix_all_pages_in_one,
        'la_caixa|caixabank': PageSplitter.divide_by_sections,
        'bbva': PageSplitter.mix_all_pages_in_one
    }



    @staticmethod
    def resolve_cid_chars(text: str, offset: int = 0) -> str:
        result = text[::]
        cids = re.findall('\(cid:[0-9]+\)', text)
        for cid in set(cids):
            cid_code = re.search('[0-9]+', cid).group()
            result = result.replace(cid, chr(int(cid_code) + offset))
        return result

    @staticmethod
    def find_nested_tables(tables):
        table_to_inner_tables = {}
        size_sorted_tables = sorted(tables, key=lambda t: (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1]), reverse=True)
        for idx, table1 in enumerate(size_sorted_tables):
            table1_x0, table1_y0, table1_x1, table1_y1 = table1.bbox
            for table2 in size_sorted_tables[idx + 1:]:
                table2_x0, table2_y0, table2_x1, table2_y1 = table2.bbox
                if (table2_y0 >= table1_y0) and (table2_y1 <= table1_y1):
                    if table1 in table_to_inner_tables:
                        table_to_inner_tables[table1].append(table2)
                    else:
                        table_to_inner_tables[table1] = [table2]
        return table_to_inner_tables

    @staticmethod
    def find_non_table_sections(tables: List[pdfplumber.table.Table]) -> List[pdfplumber.page.CroppedPage]:
        if not tables:
            return []
        # assuming only one table (horizontally) per column, then there is no two tables with the same y0 coord
        sorted_tables = sorted(tables, key=lambda t: t.bbox[1])
        sections = []
        prev_bbox = None
        for table in sorted_tables:
            table_page = table.page
            page_x0, page_y0, page_x1, page_y1 = table_page.bbox
            if not prev_bbox:
                prev_x0, prev_y0, prev_x1, prev_y1 = page_x0, page_y0, page_x1, page_y0
            else:
                prev_x0, prev_y0, prev_x1, prev_y1 = prev_bbox
            table_x0, table_y0, table_x1, table_y1 = table.bbox
            above_section_bbox = (page_x0, (prev_y1 + Decimal(0.1)), page_x1, (table_y0 - Decimal(0.1)))
            sections.append(table_page.crop(above_section_bbox))
            prev_bbox = table.bbox
        table = tables[-1]
        table_page = table.page
        page_x0, page_y0, page_x1, page_y1 = table_page.bbox
        table_x0, table_y0, table_x1, table_y1 = table.bbox
        below_section_bbox = (page_x0, (table_y1 + Decimal(0.1)), page_x1, page_y1)
        sections.append(table_page.crop(below_section_bbox))
        return sections

    @staticmethod
    def find_non_table_sections_group_by_page(
            page_to_tables: Dict[int, List[pdfplumber.table.Table]]
    ) -> Dict[int, List[pdfplumber.page.CroppedPage]]:
        page_to_non_table_sections = {}
        for page_number, tables in page_to_tables.items():
            non_table_sections = PdfToTextConverter.find_non_table_sections(tables)
            page_to_non_table_sections[page_number] = non_table_sections
        return page_to_non_table_sections

    @classmethod
    def pdf_to_text(
            cls,
            pdf_path: Union[str, io.BytesIO],
            table_starter_to_info: Dict[str, Dict],
            stoppers: List[str],
            starter_to_section_info: Optional[Dict[str, str]],
            section_stoppers: List[str],
            table_settings_with_lines: dict,
            table_settings_without_lines: dict,
            bank_name: str,
            laparams=None
    ) -> str:
        pdf = pdfplumber.open(pdf_path, laparams=laparams)
        if bank_name.lower() == 'abanca':
            zero_cut_factor = Decimal(0)
            x1_cut_factor = Decimal(0.058)
            cut_factors = [x1_cut_factor, zero_cut_factor, zero_cut_factor, zero_cut_factor]
            cut_pages = cls.__cut_pdf_pages(cut_factors, pdf.pages)
            for idx, cut_page in enumerate(cut_pages):
                pdf.pages[idx] = cut_page

        page_splitter = cls.__get_page_splitter(bank_name.lower(), pdf)
        text = ''
        last_table_id_used = None
        for page_number, (post_table_name, page_chars, page_words, page_width) in enumerate(page_splitter(pdf, starter_to_section_info, section_stoppers)):
            section_text, last_table_id_used = proccess_non_table_section(
                {page_number+1: page_chars},
                {page_number+1: page_words},
                table_starter_to_info,
                stoppers,
                bank_name,
                page_width,
                post_table_name,
                last_table_id_used
            )
            text += (section_text or '').strip()
            text += '\n\n'
        text = re.sub('\n{3,}', '\n\n', text).strip()
        text = PostProcessor.apply_all_transforms(text, bank_name)
        return text

    @classmethod
    def __get_page_splitter(cls, bank_name: str, pdf):
        return cls.__bank_name_to_page_splitter.get(bank_name.lower(), PageSplitter.default_page_splitter)

    @staticmethod
    def __cut_pdf_pages(
            cut_factors: List[Decimal], pages: List[pdfplumber.page.Page]
    ) -> List[pdfplumber.page.Page]:
        x1_cut_factor, y1_cut_factor, x2_cut_factor, y2_cut_factor = cut_factors
        cut_pages = []
        for page in pages:
            x1, y1, x2, y2 = page.bbox
            width, height = (x2 - x1), (y2 - y1)
            new_x1 = x1 + (width * x1_cut_factor)
            new_y1 = y1 + (height * y1_cut_factor)
            new_x2 = x2 - (width * x2_cut_factor)
            new_y2 = y2 - (height * y2_cut_factor)
            new_bbox = (new_x1, new_y1, new_x2, new_y2)
            cropped_page = page.crop(new_bbox)
            cut_pages.append(cropped_page)
        return cut_pages
