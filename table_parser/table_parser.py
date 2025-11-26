import regex as re
import pandas as pd
from typing import List, Tuple, Dict, Optional, Union


class TableParser:

    @classmethod
    def _drop_table_headers(cls, df: pd.DataFrame, table_info: dict) -> Tuple[pd.DataFrame, str]:
        if df.empty:
            return df, ''
        if 'start_data_idx' in table_info:
            start_data_idx = table_info['start_data_idx']
            return df.iloc[start_data_idx:], ''

        col_names = table_info['col_name_to_info'].keys()
        matched_idxs = df.index[df['text'].str.lower().str.contains('|'.join(col_names), case=False)]
        min_matched_idx = min(matched_idxs) if not matched_idxs.empty else 0
        prev_text = '\n'.join(df.iloc[: (min_matched_idx - 1)]['text']) if min_matched_idx > 1 else None
        return df.iloc[min_matched_idx+1:].reset_index(drop=True), prev_text

    @classmethod
    def _make_table(cls, df: pd.DataFrame, page_width: Union[int, float], col_name_to_info: dict) -> Tuple[pd.DataFrame, str]:
        multiline_and_offset_col_name_to_info = {
            col_name: col_info for col_name, col_info in col_name_to_info.items()
            if ((col_info['is_multiline'] is True) or (col_info.get('is_row_offset') is True))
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
            if cls._are_all_mandatory_cols_filled(candidate_row, mandatory_col_names):
                table = table._append(candidate_row, ignore_index=True)
                last_used_idx = idx
                was_prev_row_used = True
            elif (not table.empty) and was_prev_row_used:
                candidate_multiline_or_offset_values, remaining_text = cls._split_cols(row['text'].strip(), page_width, multiline_and_offset_col_name_to_info)
                if remaining_text:
                    was_prev_row_used = False
                    continue
                last_table_row = dict(table.iloc[-1])
                merged_row = cls._merge_rows_with_string_values(last_table_row, candidate_multiline_or_offset_values, multiline_and_offset_col_name_to_info)
                table.iloc[-1] = merged_row
                was_prev_row_used = True
                if any((val is not None for val in candidate_multiline_or_offset_values.values())):
                    last_used_idx = idx
            else:
                was_prev_row_used = False
        if last_used_idx < (df.shape[0] - 1):
            post_text = '\n'.join(df.iloc[last_used_idx + 1:]['text'])
        return table, post_text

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
    def _parse_generic_field(
            cls, text: str, regex_exp: str, literal_replace_type: Optional[str]
    ) -> Tuple[Optional[str], str]:
        parser = re.compile(regex_exp, flags=re.IGNORECASE)
        if match := parser.search(string=text):
            field_value = match.group()
            remaining_text = cls.__remove_found_value(parser, field_value, text, literal_replace_type)
            return field_value.strip(), remaining_text
        return None, text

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

    @staticmethod
    def _merge_rows_with_string_values(
            last_table_row: dict,
            candidate_multiline_or_offset_values: dict,
            multiline_and_offset_col_name_to_info: dict
    ) -> dict:
        merged_row = {**last_table_row}
        for row, value in candidate_multiline_or_offset_values.items():
            if value is None:
                continue
            if multiline_and_offset_col_name_to_info[row].get('is_row_offset') is True:
                merged_row[row] = f'{(merged_row[row] or "")} {value}'
            elif last_table_row.get(row) is not None:
                merged_row[row] = f'{(merged_row[row] or "")} {value}'
        return merged_row


    @staticmethod
    def _are_all_mandatory_cols_filled(row: Dict[str, str], mandatory_col_names: List[Optional[str]]) -> bool:
        for col_name in mandatory_col_names:
            if not row.get(col_name):
                return False
        return True

    @classmethod
    def _search_first_mandatory_col_name(cls, col_name_to_info: dict) -> Optional[str]:
        mandatory_col_names = cls._search_mandatory_col_names(col_name_to_info)
        return (mandatory_col_names + [None])[0]

    @staticmethod
    def _search_mandatory_col_names(col_name_to_info: dict) -> List[Optional[str]]:
        return [
            col_name for col_name, col_info in col_name_to_info.items() if not col_info['is_optional']
        ]

    @staticmethod
    def _search_optional_col_names(col_name_to_info: dict) -> List[Optional[str]]:
        return [
            col_name for col_name, col_info in col_name_to_info.items() if col_info['is_optional']
        ]

    @staticmethod
    def _sort_cols_by_priority(col_name_to_info: dict) -> dict:
        if not all(col_info.get('priority') is not None for col_info in col_name_to_info.values()):
            return col_name_to_info
        return dict(sorted(col_name_to_info.items(), key=lambda item: item[1]['priority']))
