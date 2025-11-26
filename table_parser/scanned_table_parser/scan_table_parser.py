import pandas as pd
from functools import cmp_to_key
from typing import Tuple
from ..table_parser import TableParser
from ..table_formatter import TableFormatter


class ScanTableParser(TableParser):

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: int, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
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
        df_orig = df.copy()
        ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False)\
            .agg({'top': 'min',
                  'left': 'min'})\
            .rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
        df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
        y_tolerance = df_orig[df['text'].str.len() > 2]['height'].mean() // 2
        df = cls._custom_df_sort_with_tolerance_in_y(df, y_tolerance)

        df = df[(df.conf != -1)]
        df = df[(df.text != " ")]
        df = df[(df.top != 0)]
        df = df[df.text.str.contains('[A-Za-z0-9€$%/—\\-]')]

        df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > 20  # TODO CAMBIAR ESTO POR UN VALOR EXTRAIDO DE LA ALTURA MEDIA DE CARACTER
        any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
        df['row'] = (df['prev_top_change'] & any_BPL).cumsum()
        return df.reset_index(drop=True)

    @classmethod
    def _add_change_continue_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return df

        df["right"] = df.left + df.width
        df['prev_right'] = df.groupby(['row'])['right'].shift(1)
        df['kind_of_char'] = df.apply(cls.__cell_is_number, axis=1)
        df['prev_kind_of_char'] = df.groupby(['row'])['kind_of_char'].shift(1)
        df_from_second_row = df[df['row'] > 0]
        mean_char_width = (df_from_second_row.width / df_from_second_row.text.str.len()).mean()
        df['change_continue'] = df.apply(
            lambda row: cls.f_left(row, mean_char_width=mean_char_width), axis=1
        )  # columna "cambia" contendrá el valor cambia, si la distancia de left con respecto de right de la anterior palabra es mayor que el ancho medio de caracter multiplicado por "multiplier"
        df.loc[pd.isna(df.prev_right), 'change_continue'] = "change"  # tendremos nan en las primeras palabras de cada fila/parrafo, ya que no tienen una palabra anterior. Las reemplazamos por cambia
        return df.reset_index(drop=True)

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
    def _custom_df_sort_with_tolerance_in_y(df, y_tolerance):
        def comparer(item1, item2):
            row_label1, row_content1 = item1
            row_label2, row_content2 = item2
            top_by_line1, left_by_line1, word_num1 = map(int, (
            row_content1['top_by_line'], row_content1['left_by_line'], row_content1['word_num']))
            top_by_line2, left_by_line2, word_num2 = map(int, (
            row_content2['top_by_line'], row_content2['left_by_line'], row_content2['word_num']))

            if abs(top_by_line1 - top_by_line2) < y_tolerance:
                if left_by_line1 > left_by_line2:
                    return 1
                elif left_by_line1 < left_by_line2:
                    return -1
                else:
                    if word_num1 > word_num2:
                        return 1
                    elif word_num1 < word_num2:
                        return -1
                    else:
                        return 0
            elif top_by_line1 > top_by_line2:
                return 1
            else:
                return -1

        tmp_dict = df.to_dict(orient='index')
        sorted_dict = dict(sorted(tmp_dict.items(), key=cmp_to_key(comparer)))
        sorted_df = pd.DataFrame.from_dict(sorted_dict, orient='index').reset_index(drop=True)
        return sorted_df

    @staticmethod
    def f_left(
            row: pd.Series,
            mean_char_width: float,
            big_tolerance_factor: float = 1.7,
            small_tolerance_factor: float = 1.15
    ) -> str:
        if row['left'] > (row['prev_right'] + (mean_char_width * big_tolerance_factor)) or\
                (
                        (row['left'] > (row['prev_right'] + (mean_char_width * small_tolerance_factor))) and
                        (row['kind_of_char'] > row['prev_kind_of_char'])
                ):
            val = "change"
        else:
            val = "continue"
        return val

    @staticmethod
    def __cell_is_number(row: pd.Series) -> str:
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