import re
import pandas as pd
from typing import Tuple, Optional


class DigSabadellAuthSignsTableParser:

    __account_number_parser = re.compile('^[a-z]{2} *[0-9]+[0-9 ]+', flags=re.IGNORECASE)
    __name_parser = re.compile('^[a-zñáéíóú\- ]+(?=[^0-9])', flags=re.IGNORECASE)
    __cif_parser = re.compile('^[a-z0-9][0-9]+[a-z]?', re.IGNORECASE)
    __type_parser = re.compile('.+')  #TODO: list with allowed values

    @classmethod
    def parse(cls, df: pd.DataFrame, _) -> Tuple[pd.DataFrame, str, str]:
        df = cls.__add_rows_to_df(df)
        df_text_by_row = df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row_no_header, prev_text = cls.__drop_table_headers(df_text_by_row)
        table, post_text = cls.__make_table(df_text_by_row_no_header)
        return table, prev_text, post_text

    @staticmethod
    def __add_rows_to_df(df: pd.DataFrame) -> pd.DataFrame:
        rows = [0]
        prev_top = df['top'][0]
        for top in df['top'][1:]:
            row = rows[-1] + (0 if abs(prev_top - top) < 2 else 1)
            rows.append(row)
            prev_top = top
        df['row'] = rows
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


if __name__ == '__main__':
    from decimal import Decimal


    df = pd.DataFrame(
        {'level': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None, 10: None,
                   11: None, 12: None, 13: None, 14: None, 15: None, 16: None, 17: None, 18: None, 19: None, 20: None,
                   21: None, 22: None, 23: None, 24: None, 25: None, 26: None, 27: None, 28: None, 29: None, 30: None,
                   31: None, 32: None, 33: None, 34: None, 35: None, 36: None, 37: None, 38: None, 39: None, 40: None,
                   41: None, 42: None, 43: None, 44: None, 45: None, 46: None, 47: None, 48: None, 49: None, 50: None,
                   51: None, 52: None, 53: None, 54: None, 55: None, 56: None, 57: None, 58: None, 59: None, 60: None,
                   61: None, 62: None, 63: None, 64: None, 65: None, 66: None, 67: None, 68: None, 69: None, 70: None,
                   71: None, 72: None, 73: None, 74: None, 75: None, 76: None, 77: None, 78: None, 79: None, 80: None,
                   81: None, 82: None, 83: None, 84: None, 85: None, 86: None, 87: None, 88: None, 89: None, 90: None,
                   91: None, 92: None, 93: None, 94: None, 95: None, 96: None, 97: None, 98: None, 99: None},
         'page_num': {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1, 11: 1, 12: 1, 13: 1, 14: 1,
                      15: 1, 16: 1, 17: 1, 18: 1, 19: 1, 20: 1, 21: 1, 22: 1, 23: 1, 24: 1, 25: 1, 26: 1, 27: 1, 28: 1,
                      29: 1, 30: 1, 31: 1, 32: 1, 33: 1, 34: 1, 35: 1, 36: 1, 37: 1, 38: 1, 39: 1, 40: 1, 41: 1, 42: 1,
                      43: 1, 44: 1, 45: 1, 46: 1, 47: 1, 48: 1, 49: 1, 50: 1, 51: 1, 52: 1, 53: 1, 54: 1, 55: 1, 56: 1,
                      57: 1, 58: 1, 59: 1, 60: 1, 61: 1, 62: 1, 63: 1, 64: 1, 65: 1, 66: 1, 67: 1, 68: 1, 69: 1, 70: 1,
                      71: 1, 72: 1, 73: 1, 74: 1, 75: 1, 76: 1, 77: 1, 78: 1, 79: 1, 80: 1, 81: 1, 82: 1, 83: 1, 84: 1,
                      85: 1, 86: 1, 87: 1, 88: 1, 89: 1, 90: 1, 91: 1, 92: 1, 93: 1, 94: 1, 95: 1, 96: 1, 97: 1, 98: 1,
                      99: 1},
         'block_num': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None,
                       10: None, 11: None, 12: None, 13: None, 14: None, 15: None, 16: None, 17: None, 18: None,
                       19: None, 20: None, 21: None, 22: None, 23: None, 24: None, 25: None, 26: None, 27: None,
                       28: None, 29: None, 30: None, 31: None, 32: None, 33: None, 34: None, 35: None, 36: None,
                       37: None, 38: None, 39: None, 40: None, 41: None, 42: None, 43: None, 44: None, 45: None,
                       46: None, 47: None, 48: None, 49: None, 50: None, 51: None, 52: None, 53: None, 54: None,
                       55: None, 56: None, 57: None, 58: None, 59: None, 60: None, 61: None, 62: None, 63: None,
                       64: None, 65: None, 66: None, 67: None, 68: None, 69: None, 70: None, 71: None, 72: None,
                       73: None, 74: None, 75: None, 76: None, 77: None, 78: None, 79: None, 80: None, 81: None,
                       82: None, 83: None, 84: None, 85: None, 86: None, 87: None, 88: None, 89: None, 90: None,
                       91: None, 92: None, 93: None, 94: None, 95: None, 96: None, 97: None, 98: None, 99: None},
         'par_num': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None, 10: None,
                     11: None, 12: None, 13: None, 14: None, 15: None, 16: None, 17: None, 18: None, 19: None, 20: None,
                     21: None, 22: None, 23: None, 24: None, 25: None, 26: None, 27: None, 28: None, 29: None, 30: None,
                     31: None, 32: None, 33: None, 34: None, 35: None, 36: None, 37: None, 38: None, 39: None, 40: None,
                     41: None, 42: None, 43: None, 44: None, 45: None, 46: None, 47: None, 48: None, 49: None, 50: None,
                     51: None, 52: None, 53: None, 54: None, 55: None, 56: None, 57: None, 58: None, 59: None, 60: None,
                     61: None, 62: None, 63: None, 64: None, 65: None, 66: None, 67: None, 68: None, 69: None, 70: None,
                     71: None, 72: None, 73: None, 74: None, 75: None, 76: None, 77: None, 78: None, 79: None, 80: None,
                     81: None, 82: None, 83: None, 84: None, 85: None, 86: None, 87: None, 88: None, 89: None, 90: None,
                     91: None, 92: None, 93: None, 94: None, 95: None, 96: None, 97: None, 98: None, 99: None},
         'line_num': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None,
                      10: None, 11: None, 12: None, 13: None, 14: None, 15: None, 16: None, 17: None, 18: None,
                      19: None, 20: None, 21: None, 22: None, 23: None, 24: None, 25: None, 26: None, 27: None,
                      28: None, 29: None, 30: None, 31: None, 32: None, 33: None, 34: None, 35: None, 36: None,
                      37: None, 38: None, 39: None, 40: None, 41: None, 42: None, 43: None, 44: None, 45: None,
                      46: None, 47: None, 48: None, 49: None, 50: None, 51: None, 52: None, 53: None, 54: None,
                      55: None, 56: None, 57: None, 58: None, 59: None, 60: None, 61: None, 62: None, 63: None,
                      64: None, 65: None, 66: None, 67: None, 68: None, 69: None, 70: None, 71: None, 72: None,
                      73: None, 74: None, 75: None, 76: None, 77: None, 78: None, 79: None, 80: None, 81: None,
                      82: None, 83: None, 84: None, 85: None, 86: None, 87: None, 88: None, 89: None, 90: None,
                      91: None, 92: None, 93: None, 94: None, 95: None, 96: None, 97: None, 98: None, 99: None},
         'word_num': {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9, 10: 10, 11: 11, 12: 12, 13: 13,
                      14: 14, 15: 15, 16: 16, 17: 17, 18: 18, 19: 19, 20: 20, 21: 21, 22: 22, 23: 23, 24: 24, 25: 25,
                      26: 26, 27: 27, 28: 28, 29: 29, 30: 30, 31: 31, 32: 32, 33: 33, 34: 34, 35: 35, 36: 36, 37: 37,
                      38: 38, 39: 39, 40: 40, 41: 41, 42: 42, 43: 43, 44: 44, 45: 45, 46: 46, 47: 47, 48: 48, 49: 49,
                      50: 50, 51: 51, 52: 52, 53: 53, 54: 54, 55: 55, 56: 56, 57: 57, 58: 58, 59: 59, 60: 60, 61: 61,
                      62: 62, 63: 63, 64: 64, 65: 65, 66: 66, 67: 67, 68: 68, 69: 69, 70: 70, 71: 71, 72: 72, 73: 73,
                      74: 74, 75: 75, 76: 76, 77: 77, 78: 78, 79: 79, 80: 80, 81: 81, 82: 82, 83: 83, 84: 84, 85: 85,
                      86: 86, 87: 87, 88: 88, 89: 89, 90: 90, 91: 91, 92: 92, 93: 93, 94: 94, 95: 95, 96: 96, 97: 97,
                      98: 98, 99: 99},
         'left': {0: Decimal('42.500'), 1: Decimal('78.305'), 2: Decimal('42.500'), 3: Decimal('62.604'),
                  4: Decimal('73.084'), 5: Decimal('184.250'), 6: Decimal('433.700'), 7: Decimal('530.100'),
                  8: Decimal('42.500'), 9: Decimal('65.351'), 10: Decimal('88.697'), 11: Decimal('112.043'),
                  12: Decimal('135.389'), 13: Decimal('158.735'), 14: Decimal('184.250'), 15: Decimal('203.735'),
                  16: Decimal('231.887'), 17: Decimal('269.084'), 18: Decimal('433.700'), 19: Decimal('535.300'),
                  20: Decimal('184.250'), 21: Decimal('203.735'), 22: Decimal('225.083'), 23: Decimal('248.204'),
                  24: Decimal('433.700'), 25: Decimal('535.300'), 26: Decimal('184.250'), 27: Decimal('211.205'),
                  28: Decimal('239.078'), 29: Decimal('286.211'), 30: Decimal('433.700'), 31: Decimal('535.300'),
                  32: Decimal('184.250'), 33: Decimal('211.205'), 34: Decimal('238.466'), 35: Decimal('287.795'),
                  36: Decimal('433.700'), 37: Decimal('535.300'), 38: Decimal('184.250'), 39: Decimal('217.118'),
                  40: Decimal('244.109'), 41: Decimal('433.700'), 42: Decimal('535.300'), 43: Decimal('184.250'),
                  44: Decimal('218.261'), 45: Decimal('274.034'), 46: Decimal('307.910'), 47: Decimal('433.700'),
                  48: Decimal('535.300'), 49: Decimal('184.250'), 50: Decimal('206.705'), 51: Decimal('232.166'),
                  52: Decimal('433.700'), 53: Decimal('535.300'), 54: Decimal('184.250'), 55: Decimal('208.946'),
                  56: Decimal('254.495'), 57: Decimal('433.700'), 58: Decimal('535.300'), 59: Decimal('42.500'),
                  60: Decimal('84.340'), 61: Decimal('98.560'), 62: Decimal('111.660'), 63: Decimal('132.780'),
                  64: Decimal('145.880'), 65: Decimal('42.500'), 66: Decimal('71.610'), 67: Decimal('84.710'),
                  68: Decimal('126.550'), 69: Decimal('42.500'), 70: Decimal('42.500'), 71: Decimal('82.170'),
                  72: Decimal('117.350'), 73: Decimal('561.200'), 74: Decimal('42.500'), 75: Decimal('57.050'),
                  76: Decimal('63.600'), 77: Decimal('84.500'), 78: Decimal('93.800'), 79: Decimal('96.300'),
                  80: Decimal('103.700'), 81: Decimal('117.050'), 82: Decimal('131.100'), 83: Decimal('138.200'),
                  84: Decimal('159.200'), 85: Decimal('161.700'), 86: Decimal('170.450'), 87: Decimal('176.000'),
                  88: Decimal('182.550'), 89: Decimal('201.900'), 90: Decimal('214.800'), 91: Decimal('229.050'),
                  92: Decimal('240.350'), 93: Decimal('245.750'), 94: Decimal('256.600'), 95: Decimal('279.350'),
                  96: Decimal('281.850'), 97: Decimal('289.800'), 98: Decimal('490.650'), 99: Decimal('580.005')},
         'top': {0: Decimal('291.248'), 1: Decimal('291.248'), 2: Decimal('308.208'), 3: Decimal('308.208'),
                 4: Decimal('308.208'), 5: Decimal('308.208'), 6: Decimal('308.208'), 7: Decimal('308.208'),
                 8: Decimal('324.409'), 9: Decimal('324.409'), 10: Decimal('324.409'), 11: Decimal('324.409'),
                 12: Decimal('324.409'), 13: Decimal('324.409'), 14: Decimal('324.409'), 15: Decimal('324.409'),
                 16: Decimal('324.409'), 17: Decimal('324.409'), 18: Decimal('324.409'), 19: Decimal('324.409'),
                 20: Decimal('333.959'), 21: Decimal('333.959'), 22: Decimal('333.959'), 23: Decimal('333.959'),
                 24: Decimal('333.959'), 25: Decimal('333.959'), 26: Decimal('343.509'), 27: Decimal('343.509'),
                 28: Decimal('343.509'), 29: Decimal('343.509'), 30: Decimal('343.509'), 31: Decimal('343.509'),
                 32: Decimal('353.059'), 33: Decimal('353.059'), 34: Decimal('353.059'), 35: Decimal('353.059'),
                 36: Decimal('353.059'), 37: Decimal('353.059'), 38: Decimal('362.609'), 39: Decimal('362.609'),
                 40: Decimal('362.609'), 41: Decimal('362.609'), 42: Decimal('362.609'), 43: Decimal('372.159'),
                 44: Decimal('372.159'), 45: Decimal('372.159'), 46: Decimal('372.159'), 47: Decimal('372.159'),
                 48: Decimal('372.159'), 49: Decimal('381.709'), 50: Decimal('381.709'), 51: Decimal('381.709'),
                 52: Decimal('381.709'), 53: Decimal('381.709'), 54: Decimal('391.259'), 55: Decimal('391.259'),
                 56: Decimal('391.259'), 57: Decimal('391.259'), 58: Decimal('391.259'), 59: Decimal('420.310'),
                 60: Decimal('420.310'), 61: Decimal('420.310'), 62: Decimal('420.310'), 63: Decimal('420.310'),
                 64: Decimal('420.310'), 65: Decimal('445.210'), 66: Decimal('445.210'), 67: Decimal('445.210'),
                 68: Decimal('445.210'), 69: Decimal('455.960'), 70: Decimal('554.510'), 71: Decimal('554.510'),
                 72: Decimal('554.510'), 73: Decimal('776.060'), 74: Decimal('815.705'), 75: Decimal('815.705'),
                 76: Decimal('815.705'), 77: Decimal('815.705'), 78: Decimal('815.705'), 79: Decimal('815.705'),
                 80: Decimal('815.705'), 81: Decimal('815.705'), 82: Decimal('815.705'), 83: Decimal('815.705'),
                 84: Decimal('815.705'), 85: Decimal('815.705'), 86: Decimal('815.705'), 87: Decimal('815.705'),
                 88: Decimal('815.705'), 89: Decimal('815.705'), 90: Decimal('815.705'), 91: Decimal('815.705'),
                 92: Decimal('815.705'), 93: Decimal('815.705'), 94: Decimal('815.705'), 95: Decimal('815.705'),
                 96: Decimal('815.705'), 97: Decimal('815.705'), 98: Decimal('822.226'), 99: Decimal('311.200')},
         'width': {0: Decimal('33.055'), 1: Decimal('56.188'), 2: Decimal('18.104'), 3: Decimal('8.480'),
                   4: Decimal('23.264'), 5: Decimal('27.032'), 6: Decimal('16.696'), 7: Decimal('14.144'),
                   8: Decimal('20.601'), 9: Decimal('21.096'), 10: Decimal('21.096'), 11: Decimal('21.096'),
                   12: Decimal('21.096'), 13: Decimal('21.096'), 14: Decimal('17.235'), 15: Decimal('25.902'),
                   16: Decimal('34.947'), 17: Decimal('43.002'), 18: Decimal('41.490'), 19: Decimal('31.689'),
                   20: Decimal('17.235'), 21: Decimal('19.098'), 22: Decimal('20.871'), 23: Decimal('32.211'),
                   24: Decimal('47.709'), 25: Decimal('31.689'), 26: Decimal('24.705'), 27: Decimal('25.623'),
                   28: Decimal('44.883'), 29: Decimal('17.586'), 30: Decimal('46.764'), 31: Decimal('31.689'),
                   32: Decimal('24.705'), 33: Decimal('25.011'), 34: Decimal('47.079'), 35: Decimal('40.122'),
                   36: Decimal('47.223'), 37: Decimal('31.689'), 38: Decimal('30.618'), 39: Decimal('24.741'),
                   40: Decimal('37.107'), 41: Decimal('48.015'), 42: Decimal('31.689'), 43: Decimal('31.761'),
                   44: Decimal('53.523'), 45: Decimal('31.626'), 46: Decimal('30.159'), 47: Decimal('41.751'),
                   48: Decimal('31.689'), 49: Decimal('20.205'), 50: Decimal('23.211'), 51: Decimal('28.449'),
                   52: Decimal('41.850'), 53: Decimal('31.689'), 54: Decimal('22.446'), 55: Decimal('43.299'),
                   56: Decimal('49.221'), 57: Decimal('47.403'), 58: Decimal('31.689'), 59: Decimal('39.340'),
                   60: Decimal('11.720'), 61: Decimal('10.600'), 62: Decimal('18.620'), 63: Decimal('10.600'),
                   64: Decimal('25.940'), 65: Decimal('26.610'), 66: Decimal('10.600'), 67: Decimal('39.340'),
                   68: Decimal('16.050'), 69: Decimal('16.180'), 70: Decimal('37.170'), 71: Decimal('32.680'),
                   72: Decimal('28.230'), 73: Decimal('5.860'), 74: Decimal('13.305'), 75: Decimal('5.300'),
                   76: Decimal('19.670'), 77: Decimal('8.025'), 78: Decimal('1.250'), 79: Decimal('6.180'),
                   80: Decimal('12.100'), 81: Decimal('12.775'), 82: Decimal('5.860'), 83: Decimal('19.735'),
                   84: Decimal('1.250'), 85: Decimal('7.530'), 86: Decimal('4.315'), 87: Decimal('5.300'),
                   88: Decimal('18.055'), 89: Decimal('11.695'), 90: Decimal('12.970'), 91: Decimal('10.035'),
                   92: Decimal('4.180'), 93: Decimal('9.605'), 94: Decimal('21.510'), 95: Decimal('1.250'),
                   96: Decimal('6.685'), 97: Decimal('26.120'), 98: Decimal('76.552'), 99: Decimal('5.000')},
         'height': {0: Decimal('11.000'), 1: Decimal('11.000'), 2: Decimal('8.000'), 3: Decimal('8.000'),
                    4: Decimal('8.000'), 5: Decimal('8.000'), 6: Decimal('8.000'), 7: Decimal('8.000'),
                    8: Decimal('9.000'), 9: Decimal('9.000'), 10: Decimal('9.000'), 11: Decimal('9.000'),
                    12: Decimal('9.000'), 13: Decimal('9.000'), 14: Decimal('9.000'), 15: Decimal('9.000'),
                    16: Decimal('9.000'), 17: Decimal('9.000'), 18: Decimal('9.000'), 19: Decimal('9.000'),
                    20: Decimal('9.000'), 21: Decimal('9.000'), 22: Decimal('9.000'), 23: Decimal('9.000'),
                    24: Decimal('9.000'), 25: Decimal('9.000'), 26: Decimal('9.000'), 27: Decimal('9.000'),
                    28: Decimal('9.000'), 29: Decimal('9.000'), 30: Decimal('9.000'), 31: Decimal('9.000'),
                    32: Decimal('9.000'), 33: Decimal('9.000'), 34: Decimal('9.000'), 35: Decimal('9.000'),
                    36: Decimal('9.000'), 37: Decimal('9.000'), 38: Decimal('9.000'), 39: Decimal('9.000'),
                    40: Decimal('9.000'), 41: Decimal('9.000'), 42: Decimal('9.000'), 43: Decimal('9.000'),
                    44: Decimal('9.000'), 45: Decimal('9.000'), 46: Decimal('9.000'), 47: Decimal('9.000'),
                    48: Decimal('9.000'), 49: Decimal('9.000'), 50: Decimal('9.000'), 51: Decimal('9.000'),
                    52: Decimal('9.000'), 53: Decimal('9.000'), 54: Decimal('9.000'), 55: Decimal('9.000'),
                    56: Decimal('9.000'), 57: Decimal('9.000'), 58: Decimal('9.000'), 59: Decimal('10.000'),
                    60: Decimal('10.000'), 61: Decimal('10.000'), 62: Decimal('10.000'), 63: Decimal('10.000'),
                    64: Decimal('10.000'), 65: Decimal('10.000'), 66: Decimal('10.000'), 67: Decimal('10.000'),
                    68: Decimal('10.000'), 69: Decimal('10.000'), 70: Decimal('10.000'), 71: Decimal('10.000'),
                    72: Decimal('10.000'), 73: Decimal('10.000'), 74: Decimal('5.000'), 75: Decimal('5.000'),
                    76: Decimal('5.000'), 77: Decimal('5.000'), 78: Decimal('5.000'), 79: Decimal('5.000'),
                    80: Decimal('5.000'), 81: Decimal('5.000'), 82: Decimal('5.000'), 83: Decimal('5.000'),
                    84: Decimal('5.000'), 85: Decimal('5.000'), 86: Decimal('5.000'), 87: Decimal('5.000'),
                    88: Decimal('5.000'), 89: Decimal('5.000'), 90: Decimal('5.000'), 91: Decimal('5.000'),
                    92: Decimal('5.000'), 93: Decimal('5.000'), 94: Decimal('5.000'), 95: Decimal('5.000'),
                    96: Decimal('5.000'), 97: Decimal('5.000'), 98: Decimal('7.000'), 99: Decimal('165.000')},
         'conf': {0: None, 1: None, 2: None, 3: None, 4: None, 5: None, 6: None, 7: None, 8: None, 9: None, 10: None,
                  11: None, 12: None, 13: None, 14: None, 15: None, 16: None, 17: None, 18: None, 19: None, 20: None,
                  21: None, 22: None, 23: None, 24: None, 25: None, 26: None, 27: None, 28: None, 29: None, 30: None,
                  31: None, 32: None, 33: None, 34: None, 35: None, 36: None, 37: None, 38: None, 39: None, 40: None,
                  41: None, 42: None, 43: None, 44: None, 45: None, 46: None, 47: None, 48: None, 49: None, 50: None,
                  51: None, 52: None, 53: None, 54: None, 55: None, 56: None, 57: None, 58: None, 59: None, 60: None,
                  61: None, 62: None, 63: None, 64: None, 65: None, 66: None, 67: None, 68: None, 69: None, 70: None,
                  71: None, 72: None, 73: None, 74: None, 75: None, 76: None, 77: None, 78: None, 79: None, 80: None,
                  81: None, 82: None, 83: None, 84: None, 85: None, 86: None, 87: None, 88: None, 89: None, 90: None,
                  91: None, 92: None, 93: None, 94: None, 95: None, 96: None, 97: None, 98: None, 99: None},
         'text': {0: 'Firmas', 1: 'autorizadas', 2: 'Núm.', 3: 'de', 4: 'cuenta', 5: 'Nombre', 6: 'C.I.F.', 7: 'Tipo',
                  8: 'ES24', 9: '0081', 10: '0300', 11: '6600', 12: '0184', 13: '3486', 14: 'LUIS', 15: 'ANGEL',
                  16: 'LAPARRA', 17: 'HERREROS', 18: '4604538F', 19: 'Especial', 20: 'LUIS', 21: 'JOSE', 22: 'CRUZ',
                  23: 'MATEOS', 24: '31721348R', 25: 'Especial', 26: 'MARIA', 27: 'BELEN', 28: 'ESCRIBANO', 29: 'DIAZ',
                  30: '52110486F', 31: 'Especial', 32: 'MARIA', 33: 'ELENA', 34: 'CONTRERAS', 35: 'MONTORO',
                  36: '53362538P', 37: 'Especial', 38: 'MARINA', 39: 'LOPEZ', 40: 'NAVARRO', 41: '51637396G',
                  42: 'Especial', 43: 'MYRIAM', 44: 'MONTSERRAT', 45: 'ALONSO', 46: 'MARTIN', 47: '9312349V',
                  48: 'Especial', 49: 'RAUL', 50: 'ALEJO', 51: 'GARCIA', 52: '5431265E', 53: 'Especial', 54: 'SOFIA',
                  55: 'MORALEDA', 56: 'VALENZUELA', 57: '33514608C', 58: 'Especial', 59: 'Sabadell,', 60: '22',
                  61: 'de', 62: 'Abril', 63: 'de', 64: '2021.', 65: 'Banco', 66: 'de', 67: 'Sabadell,', 68: 'S.A.',
                  69: 'P.P.', 70: 'Santiago', 71: 'Amador', 72: 'Miguel', 73: '1', 74: 'Banco', 75: 'de',
                  76: 'Sabadell,', 77: 'S.A.', 78: '-', 79: 'Av.', 80: 'Óscar', 81: 'Esplá,', 82: '37',
                  83: '(Alicante)', 84: '-', 85: 'Ins.', 86: 'R.', 87: 'M.', 88: 'Alicante,', 89: 'Tomo', 90: '4070,',
                  91: 'Folio', 92: '1,', 93: 'Hoja', 94: 'A-156980', 95: '-', 96: 'CIF', 97: 'A08000143',
                  98: 'www.bancosabadell.com', 99: 'CODSIHTO-641700-812120-00-2021-ESBG-DNO-C-224012-E742AH'}}
    )

    table, prev_text, post_text = DigSabadellAuthSignsTableParser.parse(df)
    print(table, prev_text, post_text)
