import pandas as pd
from typing import Tuple, Union
from ..dig_table_parser import DigTableParser
from table_parser.table_formatter import TableFormatter


class DigAbancaDepValEmpTableParser(DigTableParser):

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: float, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls._add_row_numbers_to_df(df)
        df = cls._add_change_continue_to_df(df)
        df_text_by_row = cls._group_text_by_row(df)
        df_text_by_row_no_header, prev_text = cls._drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls._make_table(df_text_by_row_no_header, page_width, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text

    @classmethod
    def _make_table(cls, df: pd.DataFrame, page_width: Union[int, float], col_name_to_info: dict) -> Tuple[
        pd.DataFrame, str]:
        multiline_col_name_to_info = {
            col_name: col_info for col_name, col_info in col_name_to_info.items() if col_info['is_multiline']
        }
        col_name_to_info_sorted_by_col_number = dict(sorted(col_name_to_info.items(), key=lambda t: t[1]['col_number']))
        col_names = list(col_name_to_info_sorted_by_col_number.keys())
        mandatory_col_names = cls._search_mandatory_col_names(col_name_to_info)
        post_text = None
        table = pd.DataFrame(
            None,
            columns=col_names
        )
        last_used_idx = -1
        was_prev_row_used = False
        for idx, row in df.iterrows():
            candidate_row, _ = cls._split_cols(row['text'].strip(), page_width, col_name_to_info)
            candidate_row = cls.__reorder_cols(candidate_row)
            if cls._are_all_mandatory_cols_filled(candidate_row, mandatory_col_names):
                table = table.append(candidate_row, ignore_index=True)
                last_used_idx = idx
                was_prev_row_used = True
            elif (not table.empty) and was_prev_row_used:
                candidate_multiline_values, remaining_text = cls._split_cols(row['text'].strip(), page_width,
                                                                             multiline_col_name_to_info)
                if remaining_text:
                    was_prev_row_used = False
                    continue
                last_table_row = dict(table.iloc[-1])
                merged_row = cls._merge_rows_with_string_values(last_table_row, candidate_multiline_values)
                table.iloc[-1] = merged_row
                was_prev_row_used = True
                if any((val is not None for val in candidate_multiline_values.values())):
                    last_used_idx = idx
            else:
                was_prev_row_used = False
        if last_used_idx < (df.shape[0] - 1):
            post_text = '\n'.join(df.iloc[last_used_idx + 1:]['text'])
        return table, post_text

    @staticmethod
    def __reorder_cols(row: dict) -> dict:
        depositor = row['depositante']
        product = row['Producto/Emisor']
        price = row['Precio']
        title_amount = row['Nº Títulos']
        if depositor:
            row['Valor'] = price
            row['Precio'] = None
        elif product:
            if title_amount is None:
                row['Nº Títulos'] = price
                row['Precio'] = None
        return row


