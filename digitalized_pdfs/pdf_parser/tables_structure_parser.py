import io
import os
import fitz
import decimal
import pathlib
import pdfplumber
from typing import List, Union
from functools import cmp_to_key


class TableStructureParser:

    @staticmethod
    def __words_object_comparer(word1: dict, word2: dict) -> int:
        if abs(word1['bottom'] - word2['top']) < 15:
            return 0
        return 1 if word1['top'] > word2['top'] else -1

    @staticmethod
    def __find_rows(row_sorted_words: List[dict]) -> List[List[dict]]:
        idx = 0
        rows = []
        while idx < (len(row_sorted_words) - 1):
            w = row_sorted_words[idx]
            row = [w]
            idx += 1
            while idx < (len(row_sorted_words)) and (row_sorted_words[idx]['top'] - w['bottom']) < 10:
                row.append(row_sorted_words[idx])
                idx += 1
            rows.append(row)
        return rows

    @staticmethod
    def __find_Ycoords_between_rows(rows: List[List[dict]]) -> List[decimal.Decimal]:
        upper_limits_per_row = list(map(lambda row: min(row, key=lambda word: word['top'])['top'], rows))
        lower_limits_per_row = list(map(lambda row: max(row, key=lambda word: word['bottom'])['bottom'], rows))
        limits_between_rows = list(zip(lower_limits_per_row[:-1], upper_limits_per_row[1:]))
        return list(map(lambda t: (t[0] + t[1]) / 2, limits_between_rows))

    @staticmethod
    def draw_horizontal_lines(
            pdf_path: Union[str, io.BytesIO], table_settings: dict, output_folder: str = None
    ) -> Union[io.BytesIO, str]:
        if type(pdf_path) is io.BytesIO:
            in_stream = pdf_path
            in_stream.seek(0)
            fitz_pdf = fitz.open(stream=in_stream, filetype='pdf')
        else:
            fitz_pdf = fitz.open(pdf_path)
        pdfp_pdf = pdfplumber.open(pdf_path)

        for page in pdfp_pdf.pages:
            tables = page.find_tables(table_settings=table_settings)
            for table in tables:
                cropped_table = table.page.crop(table.bbox)
                words = cropped_table.extract_words()
                row_sorted_words = sorted(words, key=cmp_to_key(TableStructureParser.__words_object_comparer))
                rows = TableStructureParser.__find_rows(row_sorted_words)
                Ycoords_between_rows = TableStructureParser.__find_Ycoords_between_rows(rows)

                table_x0, table_y0, table_x1, table_y1 = cropped_table.bbox
                for line_Ycoord in Ycoords_between_rows[1:]:
                    p1 = (table_x0, line_Ycoord)
                    p2 = (table_x1, line_Ycoord)
                    list(fitz_pdf.pages())[page.page_number - 1].draw_line(p1, p2)

        if output_folder:
            if not os.path.exists(output_folder):
                os.makedirs(output_folder)
            output_path = pathlib.Path(output_folder).joinpath(pathlib.Path(pdf_path).name)
            fitz_pdf.save(output_path)
            return str(output_path)
        else:
            out_stream = io.BytesIO()
            fitz_pdf.save(out_stream)
            return out_stream

        # if not os.path.exists(output_folder):
        #     os.makedirs(output_folder)
        # output_path = pathlib.Path(output_folder).joinpath(pathlib.Path(pdf_path).name)
        # fitz_pdf.save(output_path)
        # return str(output_path)
