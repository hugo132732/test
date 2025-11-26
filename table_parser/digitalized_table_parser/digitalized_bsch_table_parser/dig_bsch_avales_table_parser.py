import json
import re
from typing import Optional, Tuple, Union

import pandas as pd

from table_parser.table_formatter import TableFormatter
from ..dig_table_parser import DigTableParser


class DigBschAvalesTableParser(DigTableParser):
    with open('Utils/currencies.json', 'r', encoding='utf-8') as fp:
        currencies = json.load(fp)['currencies']
    currencies_re = '|'.join(' ?'.join(curr.lower()) for curr in currencies)

    @staticmethod
    def __remove_found_value(
            parser: re.Pattern, field_value: str, text: str, literal_replace_type: Optional[str]
    ) -> str:
        remaining_text = text
        if literal_replace_type is None:
            remaining_text = parser.sub(repl='', string=text).strip()
        elif literal_replace_type == 'common':
            prev_text, sep, post_text = text.partition(field_value)
            remaining_text = prev_text + post_text
        elif literal_replace_type == 'reverse':
            prev_text, sep, post_text = text.rpartition(field_value)
            remaining_text = prev_text + post_text
        return remaining_text.strip()

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: float, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info'].copy()
        df = cls._add_row_numbers_to_df(df)
        df = cls._add_change_continue_to_df(df)
        df_text_by_row = cls._group_text_by_row(df)
        df_text_by_row = cls.__reorder_recipients(df_text_by_row)
        cls.__update_sign_risk_currency_col_name(col_name_to_info, df_text_by_row)
        df_text_by_row_no_header, prev_text = cls._drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls._make_table(df_text_by_row_no_header, page_width, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text

    @classmethod
    def _parse_generic_field(
            cls, text: str, regex_exp: str, literal_replace_type: Optional[str]
    ) -> Tuple[Optional[str], str]:
        parser = re.compile(regex_exp, flags=re.IGNORECASE)
        if match := parser.search(string=text):
            if len(match.groups()) > 0 and match.groups()[0] is not None:
                field_value = ''.join(match.groups())
            else:
                field_value = match.group()
            remaining_text = cls.__remove_found_value(parser, field_value, text, literal_replace_type)
            return field_value.strip(), remaining_text

        return None, text

    @classmethod
    def _split_cols(cls, row_text: str, page_width: Union[int, float], col_name_to_info: dict) -> Tuple[dict, str]:
        row_dict = {}
        remaining_row_text = row_text
        sorted_col_name_to_info = cls._sort_cols_by_priority(col_name_to_info)
        for col_name, col_info in sorted_col_name_to_info.items():
            value, remaining_row_text = cls._parse_generic_field(
                remaining_row_text, col_info['regex'], col_info.get('literal_replace_type')
            )
            row_dict[col_name] = value
        return row_dict, remaining_row_text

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
    def __reorder_cols(candidate_row: dict) -> dict:
        limit = candidate_row['Límite']
        executed_amount = candidate_row['Importe ejecutado']
        sign_risk_currency = candidate_row['Riesgo de firma_divisa']
        currency = (candidate_row['Divisa'] or '').lower().replace(' ', '')

        if limit and executed_amount and sign_risk_currency:
            pass
        elif limit and executed_amount:
            if currency == 'eur':
                pass
            else:
                candidate_row['Límite'] = None
                candidate_row['Importe ejecutado'] = limit
                candidate_row['Riesgo de firma_divisa'] = executed_amount
                return candidate_row
        elif limit:
            candidate_row['Límite'] = None
            candidate_row['Importe ejecutado'] = limit

        return candidate_row

    @staticmethod
    def __reorder_recipients(df_text_by_row: pd.DataFrame) -> pd.DataFrame:
        idxs = df_text_by_row.index[df_text_by_row['text'].apply(str).str.contains('^Destinatario:')]
        for idx in idxs:
            df_text_by_row.at[idx - 1, 'text'] += f'\t{df_text_by_row.iloc[idx]["text"]}'
        df_text_by_row.drop(idxs, inplace=True)
        df_text_by_row.reset_index(drop=True, inplace=True)
        df_text_by_row['row'] = df_text_by_row.index
        return df_text_by_row

    @classmethod
    def __update_sign_risk_currency_col_name(cls, col_name_to_info: dict, df_text_by_row: pd.DataFrame):
        df_candidate_rows = df_text_by_row[:4]
        df_candidate_rows = df_candidate_rows[
            df_candidate_rows['text'].str.contains(f'divisa *(\t)? *({cls.currencies_re})', regex=True, case=False)]
        if df_candidate_rows.empty:
            return
        first_ocurrence = df_candidate_rows.iloc[0]
        currency = re.search(f'divisa *(\t)? *({cls.currencies_re})', first_ocurrence['text'], re.IGNORECASE).group(2)
        updated_col_name = f'Riesgo de firma_{currency.upper()}'
        col_info = col_name_to_info['Riesgo de firma_EUR']
        del col_name_to_info['Riesgo de firma_EUR']
        col_name_to_info[updated_col_name] = col_info
