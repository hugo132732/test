import json
import pandas as pd
from typing import Tuple
from decimal import Decimal
from functools import cmp_to_key
from ..table_parser import TableParser
from ..table_formatter import TableFormatter

with open('Utils/currencies.json', 'r') as fp:
    currencies = json.load(fp)['currencies']


class DigTableParser(TableParser):

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: float, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls._add_row_numbers_to_df(df)
        df = cls._add_change_continue_to_df(df)
        df_text_by_row = cls._group_text_by_row(df)  # df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row_no_header, prev_text = cls._drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls._make_table(df_text_by_row_no_header, page_width, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text

    @classmethod
    def _add_row_numbers_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
        avg_word_height = df['height'].mean()
        y_tolerance = avg_word_height // 3
        df = cls.__custom_df_sort_with_tolerance_in_y(df, y_tolerance)
        rows = [0]
        prev_top = df['top'][0]
        for top in df['top'][1:]:
            row = rows[-1] + (0 if abs(prev_top - top) < 2 else 1)
            rows.append(row)
            prev_top = top
        df['row'] = rows
        return df

    @classmethod
    def _add_change_continue_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df

        df['prev_fila'] = [-1, *(df['row'].values[:-1])]
        df["right"] = df.left + df.width
        df['prev_right'] = df.groupby(['row'])['right'].shift(1)
        df['dif_respecto_previa'] = df.left - df.prev_right
        df['kind_of_char'] = df.apply(cls.__cell_is_number, axis=1)
        df['prev_kind_of_char'] = df.groupby(['row'])['kind_of_char'].shift(1)
        df_from_second_row = df[df['row'] > 0]
        if df_from_second_row.empty:
            mean_char_width = (df.width / df.text.str.len()).mean()
        else:
            mean_char_width = (df_from_second_row.width / df_from_second_row.text.str.len()).mean()
        df['change_continue'] = df.apply(
            lambda row: cls.__f_left(row, mean_char_width=mean_char_width), axis=1
        )
        df.loc[pd.isna(df.prev_right), 'change_continue'] = "change"
        df.loc[(df['change_continue'] == 'continue') & df['text'].str.strip().str.lower().isin(currencies), 'change_continue'] = 'change'
        df.loc[(df['change_continue'] == 'continue') & df['text'].shift(1).str.strip().str.lower().isin(currencies), 'change_continue'] = 'change'
        return df

    @staticmethod
    def _group_text_by_row(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df

        res = {}
        for idx, row in df.iterrows():
            if row['change_continue'] == 'change':
                res[row['row']] = res.get(row['row'], '') + '\t' + row['text']
            elif row['change_continue'] == 'continue':
                res[row['row']] = res.get(row['row'], '') + ' ' + row['text']
        return pd.DataFrame(
            [{'row': row, 'text': text.strip()} for row, text in res.items()]
        )

    @staticmethod
    def __custom_df_sort_with_tolerance_in_y(df, y_tolerance):
        def comparer(item1, item2):
            row_label1, row_content1 = item1
            row_label2, row_content2 = item2
            top1, left1 = row_content1['top'], row_content1['left']
            top2, left2 = row_content2['top'], row_content2['left']

            if abs(top1 - top2) < y_tolerance:
                if left1 > left2:
                    return 1
                elif left1 < left2:
                    return -1
                else:
                    return 0
            elif top1 > top2:
                return 1
            else:
                return -1

        tmp_dict = df.to_dict(orient='index')
        sorted_dict = dict(sorted(tmp_dict.items(), key=cmp_to_key(comparer)))
        sorted_df = pd.DataFrame.from_dict(sorted_dict, orient='index').reset_index(drop=True)
        return sorted_df

    @staticmethod
    def __f_left(
            row: pd.Series,
            mean_char_width,
            big_tolerance_factor: float = 1.7,
            small_tolerance_factor: float = 1.15
    ) -> str:
        if Decimal.is_nan(Decimal(row['prev_right'])):
            val = "change"
        elif row['left'] > (Decimal(row['prev_right']) + Decimal(mean_char_width * big_tolerance_factor)) or\
                (
                        (row['left'] > (Decimal(row['prev_right']) + Decimal(mean_char_width * small_tolerance_factor))) and
                        (row['kind_of_char'] != row['prev_kind_of_char'])
                ):
            val = "change"
        else:
            val = "continue"
        return val

    @staticmethod
    def __cell_is_number(row: pd.Series):
        output = "alpha"
        numbers = sum(c.isdigit() for c in row.text)
        letters = sum(c.isalpha() for c in row.text)
        try:
            numeric_proportion = numbers / letters
        except ZeroDivisionError:
            if numbers > letters:
                output = "numeric"
                return output
            else:
                return output
        if numeric_proportion > 0.5:
            output = "numeric"
        return output
