import regex
import pandas as pd
from typing import Tuple, Union
from table_parser.table_formatter import TableFormatter
from ..scan_table_parser import ScanTableParser


class ScanAbancaMultifinanciacionTableParser(ScanTableParser):

    __default_mandatory_col_names = ['Nº Contrato', 'Producto', 'Saldo Dispuesto']
    __product_to_mandatory_col_names = {
        'multifinanciacion': ['Producto', 'Garantía', 'Límite', 'Relación', 'F. Aper', 'F. Vto']
    }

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
            mandatory_col_names = cls.__get_mandatory_col_names(candidate_row['Producto'])
            if cls._are_all_mandatory_cols_filled(candidate_row, mandatory_col_names):
                table = table.append(candidate_row, ignore_index=True)
                last_used_idx = idx
                was_prev_row_used = True
            elif (not table.empty) and was_prev_row_used:
                candidate_multiline_values, remaining_text = cls._split_cols(row['text'].strip(), page_width, multiline_col_name_to_info)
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

    @classmethod
    def __get_mandatory_col_names(cls, product: str) -> list:
        if product is None:
            return cls.__default_mandatory_col_names
        if regex.search('(multifinanciaci[oó]n){e<=2}', product, flags=regex.IGNORECASE):
            return cls.__product_to_mandatory_col_names['multifinanciacion']
        return cls.__product_to_mandatory_col_names.get(product.lower(), cls.__default_mandatory_col_names)

    @staticmethod
    def __reorder_cols(row: dict) -> dict:
        product = row['Producto']
        limit = row['Límite']
        limit_currency = row['Divisa_#1']
        available_balance = row['Saldo Dispuesto']
        start_date = row['F. Aper']
        return_date = row['F. Aprox. Ren']
        final_date = row['F. Vto']

        if product is None:
            return row

        if (return_date is not None) and (final_date is None):
            row['F. Vto'] = return_date
            row['F. Aprox. Ren'] = None
        if not regex.search('(multifinanciaci[oó]n){e<=2}', product, flags=regex.IGNORECASE):
            row['Saldo Dispuesto'] = limit
            row['Divisa'] = limit_currency
            row['Límite'] = None
            row['Divisa_#1'] = None
            if (available_balance is not None) and (start_date is None):
                row['F. Aper'] = available_balance

        return row

    @staticmethod
    def _merge_rows_with_string_values(last_table_row: dict, candidate_multiline_values: dict) -> dict:
        merged_row = {**last_table_row}
        key_exceptions = ('Divisa_#1', 'Divisa')
        for k, v in candidate_multiline_values.items():
            if v is None:
                continue
            if ((merged_row.get(k) is not None) and (last_table_row.get(k) is not None)) or (k in key_exceptions):
                merged_row[k] = f'{(merged_row[k] or "")} {v}'
        return merged_row
