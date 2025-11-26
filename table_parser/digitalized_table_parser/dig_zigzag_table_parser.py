import re
import pandas as pd
from typing import Tuple, List, Dict, Optional
from ..table_formatter import TableFormatter


class DigZigzagTableParser:

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: float, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls.__add_row_numbers_to_df(df)
        df_text_by_row = df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row_no_header, prev_text = cls.__drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls.__make_table(df_text_by_row_no_header, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text

    @staticmethod
    def __add_row_numbers_to_df(df: pd.DataFrame) -> pd.DataFrame:
        rows = [0]
        prev_top = df['top'][0]
        for top in df['top'][1:]:
            row = rows[-1] + (0 if abs(prev_top - top) < 2 else 1)
            rows.append(row)
            prev_top = top
        df['row'] = rows
        return df

    @staticmethod
    def __drop_table_headers(df: pd.DataFrame, table_info: dict) -> Tuple[pd.DataFrame, str]:
        if start_data_idx := table_info.get('start_data_idx'):
            return df.iloc[start_data_idx:], ''

        col_names = table_info['col_name_to_info'].keys()
        matched_idxs = df.index[df['text'].str.lower().str.contains('|'.join(col_names), case=False)]
        min_matched_idx = min(matched_idxs) if not matched_idxs.empty else 0
        prev_text = '\n'.join(df.iloc[: (min_matched_idx - 1)]['text']) if min_matched_idx > 1 else None
        return df.iloc[min_matched_idx+1:], prev_text

    @classmethod
    def __make_table(cls, df: pd.DataFrame, col_name_to_info: dict) -> Tuple[pd.DataFrame, str]:
        col_name_to_info_sorted_by_col_number = dict(sorted(col_name_to_info.items(), key=lambda t: t[1]['col_number']))
        col_names = list(col_name_to_info_sorted_by_col_number.keys())
        mandatory_col_names = cls.__search_mandatory_col_names(col_name_to_info)
        post_text = None
        table = pd.DataFrame(
            None,
            columns=col_names
        )
        idx_row_pairs = list(df.iterrows())
        idx = 0
        # for idx in range(0, df.shape[0], 2):
        while idx < df.shape[0]:
            _, row1 = idx_row_pairs[idx]
            if (idx + 1) < len(idx_row_pairs):
                _, row2 = idx_row_pairs[idx + 1]
            else:
                row2 = {'text': ''}
            new_table_row1 = cls.__split_cols(row1['text'], col_name_to_info)
            found_cols_in_row1 = {col_name for col_name, value in new_table_row1.items() if value is not None}
            remaining_cols = set(col_name_to_info) - found_cols_in_row1
            remaining_col_to_info = {col_name: col_name_to_info[col_name] for col_name in remaining_cols}
            new_table_row2 = cls.__split_cols(row2['text'], remaining_col_to_info)
            found_cols1 = {key for key, value in new_table_row1.items() if value is not None}
            found_cols2 = {key for key, value in new_table_row2.items() if value is not None}
            if len(found_cols1 & found_cols2) == 0:
                merged_new_table_row = {
                    **{col_name: new_table_row1[col_name] for col_name in found_cols1},
                    **{col_name: new_table_row2[col_name] for col_name in found_cols2}
                }
                if not cls.__are_all_mandatory_cols_filled(merged_new_table_row, mandatory_col_names):
                    # TODO: check if this row belongs to previous row
                    post_text = '\n'.join(df.iloc[idx:]['text'])
                    break
                table = table.append(merged_new_table_row, ignore_index=True)
            else:
                post_text = '\n'.join(df['text'])
            idx += 2 if found_cols2 else 1
        return table, post_text

    @classmethod
    def __split_cols(cls, row_text: str, col_name_to_info: dict) -> dict:
        row_dict = {}
        remaining_row_text = row_text
        sorted_col_name_to_info = cls.__sort_cols_by_priority(col_name_to_info)
        for col_name, col_info in sorted_col_name_to_info.items():
            value, remaining_row_text = cls.__parse_generic_field(remaining_row_text, col_info['regex'])
            row_dict[col_name] = value
        return row_dict

    @staticmethod
    def __parse_generic_field(text: str, regex_exp: str) -> Tuple[Optional[str], str]:
        parser = re.compile(regex_exp, flags=re.IGNORECASE)
        if match := parser.search(string=text):
            field_value = match.group()
            remaining_text = parser.sub(repl='', string=text).strip()
            return field_value.strip(), remaining_text
        return None, text

    @staticmethod
    def __are_all_mandatory_cols_filled(row: Dict[str, str], mandatory_col_names: List[Optional[str]]) -> bool:
        for col_name in mandatory_col_names:
            if not row.get(col_name):
                return False
        return True

    @classmethod
    def __search_first_mandatory_col_name(cls, col_name_to_info: dict) -> Optional[str]:
        mandatory_col_names = cls.__search_mandatory_col_names(col_name_to_info)
        return (mandatory_col_names + [None])[0]

    @staticmethod
    def __search_mandatory_col_names(col_name_to_info: dict) -> List[Optional[str]]:
        return [
            col_name for col_name, col_info in col_name_to_info.items() if not col_info['is_optional']
        ]

    @staticmethod
    def __search_optional_col_names(col_name_to_info: dict) -> List[Optional[str]]:
        return [
            col_name for col_name, col_info in col_name_to_info.items() if col_info['is_optional']
        ]

    @staticmethod
    def __sort_cols_by_priority(col_name_to_info: dict) -> dict:
        if not all(col_info.get('priority') is not None for col_info in col_name_to_info.values()):
            return dict(sorted(col_name_to_info.items(), key=lambda item: item[1]['col_number']))
        return dict(sorted(col_name_to_info.items(), key=lambda item: item[1]['priority']))
