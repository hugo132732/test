import re
import pandas as pd
from functools import cmp_to_key
from typing import Tuple, Optional


class ScanSabadellAuthSignsTableParser:

    __account_number_parser = re.compile('^[a-z]{2} *[0-9]+[0-9 ]+', flags=re.IGNORECASE)
    __name_parser = re.compile('^[a-zñáéíóú\- ]+(?=[^0-9])', flags=re.IGNORECASE)
    __cif_parser = re.compile('^[a-z0-9][0-9]+[a-z]?', re.IGNORECASE)
    __type_parser = re.compile('.+')  #TODO: list with allowed values

    @classmethod
    def parse(cls, df: pd.DataFrame) -> Tuple[pd.DataFrame, str, str]:
        df = cls.__add_rows_to_df(df)
        df_text_by_row = df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row_no_header, prev_text = cls.__drop_table_headers(df_text_by_row)
        table, post_text = cls.__make_table(df_text_by_row_no_header)
        return table, prev_text, post_text

    @classmethod
    def __add_rows_to_df(cls, df: pd.DataFrame) -> pd.DataFrame:
        ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False).agg(
            {'top': 'min',
             'left': 'min'}
        ).rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
        df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
        y_tolerance = df[df['text'].str.len() > 2]['height'].mean() // 3
        df = cls.__custom_df_sort_with_tolerance_in_y(df, y_tolerance)

        df = df[(df.conf != -1)]  # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
        df = df[(df.text != " ")]  # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
        df = df[(df.top != 0)]
        df = df[df.text.str.contains('[A-Za-z0-9€$/]')]  # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura

        # TODO: the range of 30 doesn't work weel for all inputs
        # avg_height = df['height'].mean()
        df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > 30  # TODO CAMBIAR ESTO POR UN VALOR EXTRAIDO DE LA ALTURA MEDIA DE CARACTER
        any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
        df['row'] = (df['prev_top_change'] & any_BPL).cumsum()  # obtenemos el numero de fila en que se encuentra cada palabra fijándonos en cuando hay cambio de bloque, parrafo o linea
        return df

    @staticmethod
    def __drop_table_headers(df: pd.DataFrame) -> Tuple[pd.DataFrame, str]:
        matched_idxs = df.index[df['text'].str.lower().str.contains('^[a-z]{2} *[0-9]+[0-9 ]+')]
        min_matched_idx = min(matched_idxs)
        prev_text = '\n'.join(df.iloc[: (min_matched_idx - 1)]['text']) if min_matched_idx > 1 else None
        return df.iloc[min_matched_idx:], prev_text

    @classmethod
    def __make_table(cls, df: pd.DataFrame) -> Tuple[pd.DataFrame, str]:
        post_text = None
        table = pd.DataFrame(
            None,
            columns=['Número de cuenta', 'Nombre', 'C.I.F', 'Tipo']
        )
        for idx, row in df.iterrows():
            row = cls.__split_cols(row['text'].strip())
            if not row['C.I.F']:
                post_text = '\n'.join(df.iloc[idx:]['text'])
                break
            table = table.append(row, ignore_index=True)
        return table, post_text

    @classmethod
    def __split_cols(cls, row_text: str) -> dict:
        account_number, ramaining_row_text = cls.__parse_generic_field(row_text, cls.__account_number_parser)
        name, ramaining_row_text = cls.__parse_generic_field(ramaining_row_text, cls.__name_parser)
        cif, ramaining_row_text = cls.__parse_generic_field(ramaining_row_text, cls.__cif_parser)
        type, ramaining_row_text = cls.__parse_generic_field(ramaining_row_text, cls.__type_parser)
        return {
            'Número de cuenta': account_number,
            'Nombre': name,
            'C.I.F': cif,
            'Tipo': type
        }

    @staticmethod
    def __parse_generic_field(text: str, parser: re.Pattern) -> Tuple[Optional[str], str]:
        match = parser.search(string=text)
        if match:
            account_number = match.group()
            remaining_text = parser.sub(repl='', string=text).strip()
            return account_number.strip(), remaining_text
        return None, text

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
