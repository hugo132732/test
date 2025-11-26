import re
import pandas as pd
from typing import Tuple, Optional
from ..table_formatter import TableFormatter
from .scan_table_parser import ScanTableParser


class ScanTableParseByCoords(ScanTableParser):

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: int, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls._add_row_numbers_to_df(df)
        df = cls._add_change_continue_to_df(df)
        table, post_text = cls._make_table(df, page_width, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, '', post_text  # table, prev_text, post_text

    @classmethod
    def _make_table(cls, df: pd.DataFrame, page_width: int, col_name_to_info: dict) -> Tuple[pd.DataFrame, str]:
        col_name_to_info_sorted_by_col_number = dict(sorted(col_name_to_info.items(), key=lambda t: t[1]['col_number']))
        col_names = list(col_name_to_info_sorted_by_col_number.keys())
        mandatory_col_names = cls._search_mandatory_col_names(col_name_to_info)
        post_text = None
        table = pd.DataFrame(
            None,
            columns=col_names
        )
        rows = sorted(set(df['row']))
        for row in rows:
            candidate_row = cls._split_cols(
                df[df['row'] == row].reset_index(drop=True), page_width, col_name_to_info
            )
            if cls._are_all_mandatory_cols_filled(candidate_row, mandatory_col_names):
                table = table.append(candidate_row, ignore_index=True)
        return table, (post_text or '')

    @classmethod
    def _split_cols(cls, df: pd.DataFrame, page_width: int, col_name_to_info: dict) -> dict:
        row_dict = {}
        remaining_df = df.copy()
        sorted_col_name_to_info = cls._sort_cols_by_priority(col_name_to_info)
        for col_name, col_info in sorted_col_name_to_info.items():
            left, right, value, remaining_df = cls._parse_generic_field(
                remaining_df, col_info['regex'], col_info.get('literal_replace_type')
            )
            if value:
                nearest_col_name = cls._select_nearest_col_name(value, left, right, page_width, col_name_to_info)
                row_dict[nearest_col_name] = value
            if remaining_df.empty:
                break
        return row_dict

    @classmethod
    def _parse_generic_field(
            cls, df: pd.DataFrame, regex_exp: str, literal_replace_type: Optional[str]
    ) -> Tuple[int, int, str, pd.DataFrame]:
        parser = re.compile(regex_exp, flags=re.IGNORECASE)
        idx, left, right, text = -1, None, None, None
        acc_text = ''
        for curr_idx, row_cotent in df.iterrows():
            if row_cotent['change_continue'] == 'continue':
                acc_text += ' ' + row_cotent['text']
            elif row_cotent['change_continue'] == 'change':
                acc_text += '\t' + row_cotent['text']
            acc_text = acc_text.strip()
            if parser.fullmatch(string=acc_text):
                if left is None:
                    left = row_cotent['left']
                idx, right, text = curr_idx, row_cotent['right'], acc_text
        return left, right, text, df[idx+1:].reset_index(drop=True)

    @staticmethod
    def _select_nearest_col_name(value, left, right, page_width, col_name_to_info):
        left = float(left)
        right = float(right)
        nearest_col_name = None
        max_overlaped_dist = 0
        for col_name, info in col_name_to_info.items():
            parser = re.compile(info['regex'], flags=re.IGNORECASE)
            if not parser.fullmatch(string=value):
                continue
            x_tolerance = info['percentage_coords']['x_tolerance']
            x0_percentage = (info['percentage_coords']['x0'] - x_tolerance) / 100
            x1_percentage = (info['percentage_coords']['x1'] - x_tolerance) / 100
            x0 = page_width * x0_percentage
            x1 = page_width * x1_percentage
            overlaped_dist = min(x1, right) - max(x0, left)
            if overlaped_dist > max_overlaped_dist:
                nearest_col_name = col_name
                max_overlaped_dist = overlaped_dist
        return nearest_col_name


