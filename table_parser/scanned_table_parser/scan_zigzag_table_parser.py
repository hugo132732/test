import re
import pandas as pd
from functools import cmp_to_key
from typing import Tuple, List, Dict, Optional
from ..table_formatter import TableFormatter


class ScanZigzagTableParser:

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: int, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls.__add_row_numbers_to_df(df)
        df = cls.__add_change_continue_to_df(df)
        df_text_by_row = cls.__group_text_by_row(df)  # df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row_no_header, prev_text = cls.__drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls.__make_table(df_text_by_row_no_header, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text

    @classmethod
    def __add_row_numbers_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
        df_orig = df.copy()
        ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False)\
            .agg({'top': 'min',
                  'left': 'min'})\
            .rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
        df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
        y_tolerance = df_orig[df['text'].str.len() > 2]['height'].mean() // 2
        df = cls.__custom_df_sort_with_tolerance_in_y(df, y_tolerance)

        df = df[(df.conf != -1)]
        df = df[(df.text != " ")]
        df = df[(df.top != 0)]
        df = df[df.text.str.contains('[A-Za-z0-9€$/]')]

        df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > 30  # TODO CAMBIAR ESTO POR UN VALOR EXTRAIDO DE LA ALTURA MEDIA DE CARACTER
        any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
        df['row'] = (df['prev_top_change'] & any_BPL).cumsum()
        return df.reset_index(drop=True)

    @classmethod
    def __add_change_continue_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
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
    def __group_text_by_row(df: pd.DataFrame) -> pd.DataFrame:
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
    def __drop_table_headers(df: pd.DataFrame, table_info: dict) -> Tuple[pd.DataFrame, str]:
        if 'start_data_idx' in table_info:
            start_data_idx = table_info['start_data_idx']
            return df.iloc[start_data_idx:], ''

        col_names = table_info['col_name_to_info'].keys()
        matched_idxs = df.index[df['text'].str.lower().str.contains('|'.join(col_names), case=False)]
        min_matched_idx = min(matched_idxs) if not matched_idxs.empty else 0
        prev_text = '\n'.join(df.iloc[: (min_matched_idx - 1)]['text']) if min_matched_idx > 1 else None
        return df.iloc[min_matched_idx+1:].reset_index(drop=True), prev_text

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
        for idx in range(0, df.shape[0], 2):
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
            return col_name_to_info
        return dict(sorted(col_name_to_info.items(), key=lambda item: item[1]['priority']))

    @staticmethod
    def __custom_df_sort_with_tolerance_in_y(df, y_tolerance):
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