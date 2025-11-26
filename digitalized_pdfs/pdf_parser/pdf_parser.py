import io
import pathlib
import pikepdf
from typing import Union, Tuple, Optional
from .pdf_to_text_converter import PdfToTextConverter
from .tables_structure_parser import TableStructureParser
import json


class PdfParser:
    with open('./Utils/config_digitalized_pdfs.json', encoding="utf-8") as json_file:
        config = json.load(json_file)
    table_settings_with_lines = config['table_settings_with_lines']
    table_settings_without_lines = config['table_settings_without_lines']

    @staticmethod
    def parse(
            pdf_path: Union[str, pathlib.Path],
            bank_name: str,
            out_folder_path: Union[str, pathlib.Path] = None,
            out_txt_path: Union[str, pathlib.Path] = None,
    ) -> Tuple[Optional[pathlib.Path], Optional[str]]:
        unlocked_pdf_stream = PdfParser.unlock_pdf(pdf_path)
        table_starter_to_info = PdfParser.config['table_word_delimiters'].get(bank_name.upper(), {})
        stoppers = PdfParser.config.get(bank_name.upper(), {}).get('stoppers', [])
        starter_to_section_info = PdfParser.config['section_word_delimiters'].get(bank_name.upper(), {}).get('starter_to_section_info', None)
        section_stoppers = PdfParser.config['section_word_delimiters'].get(bank_name.upper(), {}).get('stoppers', None)
        if 'SOCCIETE' in pdf_path:
            modified_pdf_stream = TableStructureParser.draw_horizontal_lines(
                unlocked_pdf_stream, PdfParser.table_settings_with_lines
            )
            text = PdfToTextConverter.pdf_to_text(
                modified_pdf_stream,
                table_starter_to_info,
                stoppers,
                starter_to_section_info,
                section_stoppers,
                PdfParser.table_settings_with_lines,
                PdfParser.table_settings_without_lines,
                bank_name
            )
        else:
            text = PdfToTextConverter.pdf_to_text(
                unlocked_pdf_stream,
                table_starter_to_info,
                stoppers,
                starter_to_section_info,
                section_stoppers,
                PdfParser.table_settings_with_lines,
                PdfParser.table_settings_without_lines,
                bank_name
            )
        path = None
        if out_folder_path or out_txt_path:
            path = PdfParser.save_parsed_data(
                text, out_txt_path=out_txt_path, pdf_path=pdf_path, out_folder_path=out_folder_path
            )
        return path, text

    @staticmethod
    def unlock_pdf(pdf_path: Union[pathlib.Path, str], unlocked_pdfs_folder: str = 'input/unlocked') -> io.BytesIO:
        if type(pdf_path) is str:
            pdf_path = pathlib.Path(pdf_path)
        pdf = pikepdf.open(pdf_path)
        stream = io.BytesIO()
        # new_path = pathlib.Path(unlocked_pdfs_folder).joinpath(pdf_path.name)
        pdf.save(stream)
        stream.seek(0)
        return stream

    @staticmethod
    def save_parsed_data(
            parsed_data: str,
            out_txt_path: Union[str, pathlib.Path] = None,
            pdf_path: Union[str, pathlib.Path] = None,
            out_folder_path: Union[str, pathlib.Path] = None
    ):
        if (out_txt_path is None) and (pdf_path is None and out_folder_path is None):
            raise Exception('One of next combination of optional parameters is needed: (out_txt_path) or (pdf_path, out_folder_path)')

        if not out_txt_path:
            out_txt_path = PdfParser.__make_out_txt_path(pdf_path, out_folder_path)
        with open(out_txt_path, 'w', encoding='utf-8') as fp:
            fp.write(parsed_data)
        return out_txt_path

    @staticmethod
    def __make_out_txt_path(pdf_path: Union[str, pathlib.Path], out_folder_path: [str, pathlib.Path]) -> pathlib.Path:
        if not isinstance(pdf_path, pathlib.Path):
            pdf_path = pathlib.Path(pdf_path)
        if not isinstance(out_folder_path, pathlib.Path):
            out_folder_path = pathlib.Path(out_folder_path)
        file_name_no_ext = pathlib.Path(pdf_path).name.rsplit('.', 1)[0]
        txt_file_name = f'{file_name_no_ext}.txt'
        out_txt_path = out_folder_path.joinpath(txt_file_name)
        return out_txt_path
