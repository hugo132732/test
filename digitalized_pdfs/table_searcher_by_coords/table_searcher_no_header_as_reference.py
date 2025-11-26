import json
import re
import operator
import numpy as np
import pandas as pd
from decimal import Decimal
from functools import reduce
from typing import List, Tuple, Dict, Optional, Iterable
from table_parser import DigTableParser, DigZigzagTableParser, DigBschAvalesTableParser, DigTableParseByCoords, DigAbancaDepValEmpTableParser, DigAbancaMultifinanciacionTableParser, DigDuplicatedCharsTableParser


with open('Utils/currencies.json', 'r') as fp:
    currencies = json.load(fp)['currencies']

with open('Utils/digitalized_tables_info.json', 'r', encoding='utf-8') as fp:
    tables_info = json.load(fp)

EPSILON = 10 ** -4

custom_table_parsers = {
    'abanca': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['abanca']},
        'depositos_de_valores_y_emprestitos': [DigAbancaDepValEmpTableParser.parse],
        'confirming': [DigZigzagTableParser.parse],
        'prestamos': [DigZigzagTableParser.parse, DigTableParser.parse],
        'multifinanciacion': [DigAbancaMultifinanciacionTableParser.parse]
    },
    'bankia': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['bankia']}
    },
    'bankinter': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['bankinter']}
    },
    'ibercaja': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['ibercaja']}
    },
    'la_caixa|caixabank': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['la_caixa|caixabank']}
    },
    'bbva': {
        **{table_id: [DigDuplicatedCharsTableParser.parse] for table_id in tables_info['bbva']}
    },
    'santander|bsch': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['santander|bsch']},
        'avales': [DigBschAvalesTableParser.parse]
    },
    'sabadell': {
        **{table_id: [DigTableParser.parse] for table_id in tables_info['sabadell']},
        'garantias_prestadas': [DigTableParseByCoords.parse]
    }
}


def resolve_cid_chars(text: str, offset: int = 0) -> str:
    result = text[::].replace('Ø', 'é')
    cids = re.findall('\(cid:[0-9]+\)', text)
    for cid in set(cids):
        cid_code = re.search('[0-9]+', cid).group()
        result = result.replace(cid, chr(int(cid_code) + offset))
    return result


def apply_correct_parser(
        table_parsers: List[classmethod], df: pd.DataFrame, page_width: float, table_info: dict
) -> Tuple[pd.DataFrame, str, str]:
    table, prev_table_text, post_table_text = None, None, None
    for table_parser in table_parsers:
        table, prev_table_text, post_table_text = table_parser(df, page_width, table_info)
        if not table.empty:
            break
    return table, prev_table_text, post_table_text


def remove_extra_currency_cols(table):
    currency_cols = [col_name for col_name in table.columns if
                     re.fullmatch('divisa(_#[0-9]+)?', col_name, re.IGNORECASE)]
    if not currency_cols:
        return table

    final_currency_col = 'Divisa'
    for idx, row in table.iterrows():
        if not row[final_currency_col] or pd.isna(row[final_currency_col]):
            currency = next(filter(lambda curr: ((curr is not None) and not pd.isna(curr)), row[currency_cols]))
            table.at[idx, final_currency_col] = currency
    filtered_col_names = list(filter(
        lambda col_name: not bool(re.search('divisa_#[0-9]+', col_name, re.IGNORECASE)), table.columns
    ))
    return table[filtered_col_names]


table_to_postformatter = {
    'abanca': {
        table_id: remove_extra_currency_cols for table_id in tables_info['abanca']
    },
    'bankia': {
        table_id: remove_extra_currency_cols for table_id in tables_info['bankia']
    },
    'la_caixa|caixabank': {
        table_id: remove_extra_currency_cols for table_id in tables_info['la_caixa|caixabank']
    },
    'bbva': {
        table_id: remove_extra_currency_cols for table_id in tables_info['bbva']
    }
}


def are_chars_in_same_row(prev_char: dict, curr_char: dict, y_tolerance: float) -> bool:
    return (curr_char['top'] < prev_char['bottom']) \
        or ((curr_char['top'] - prev_char['top']) < y_tolerance)


def group_chars_by_row(chars: List[dict]) -> List[List[dict]]:
    if not chars:
        return []

    avg_char_height = sum(map(lambda word: word['bottom'] - word['top'], chars)) / len(chars)
    y_tolerance = avg_char_height / 3
    chars_by_row = []
    chars_idx = 0
    while chars_idx < len(chars):
        curr_row_chars = []
        prev_char = None
        while (chars_idx < len(chars)) \
                and ((not prev_char) or are_chars_in_same_row(prev_char, chars[chars_idx], y_tolerance)):
            curr_row_chars.append(chars[chars_idx])
            prev_char = chars[chars_idx]
            chars_idx += 1
        chars_by_row.append(curr_row_chars)
    return [sorted(row_chars, key=lambda c: c['x0']) for row_chars in chars_by_row]


def search_text_in_char_list_by_row(regex_exp: str, chars: List[dict]) -> List[dict]:
    matched_chars = []
    chars_by_row = group_chars_by_row(chars)
    regex = re.compile(regex_exp, flags=re.IGNORECASE)
    for chars_row in chars_by_row:
        row_text = ''.join(map(lambda char: char['text'], chars_row)).strip()
        if match := regex.search(row_text):
            start, end = match.span(0)
            matched_chars.extend(chars_row[start:end])
            return matched_chars
    return matched_chars


def search_texts_by_regex_in_char_list(tables_info: List[dict], chars: List[dict]) -> Dict[str, list]:
    table_id_to_starter_chars = {}
    for table_info in tables_info:
        table_id = table_info['table_id']
        regex = table_info['regex']
        if text_chars := search_text_in_char_list_by_row(regex, chars):
            table_id_to_starter_chars[table_id] = text_chars
    return table_id_to_starter_chars


def search_texts_in_char_list(texts: List[str], chars: List[dict]) -> List[List[dict]]:
    texts_chars = []
    for text in texts:
        if text_chars := search_text_in_char_list_by_row(text, chars):
            texts_chars.append(text_chars)
    return texts_chars


def search_tables_boundaries(
        table_id_to_starter_chars: Dict[str, List[dict]], stoppers_chars: List[List[dict]], page_chars: List[dict]
) -> Optional[Dict[str, Tuple[Decimal, Decimal]]]:
    table_id_to_boundaries = None
    table_id_to_starter_limit = {}
    stoppers_limit = []
    if table_id_to_starter_chars:
        for table_id, chars in table_id_to_starter_chars.items():
            table_id_to_starter_limit[table_id] = min(chars, key=lambda char: char['top'])['top']
        stoppers_limit = [max(page_chars, key=lambda char: char['bottom'])['bottom']]
    if stoppers_chars:
        stoppers_limit = [
             min(stopper_chars, key=lambda char: char['top'])['top']
             for stopper_chars in stoppers_chars
         ] + stoppers_limit
    if table_id_to_starter_chars:
        table_id_to_boundaries = {}
        for table_id, starter_limit in table_id_to_starter_limit.items():
            stopper_limit = min(filter(
                lambda v: v > starter_limit, [*table_id_to_starter_limit.values(), *stoppers_limit]
            ))
            table_id_to_boundaries[table_id] = (starter_limit, stopper_limit)
    return table_id_to_boundaries


def link_table_id_to_starter_chars(
        table_starter_to_info: dict, starters_chars: List[Optional[List[dict]]]
) -> Dict[str, List[dict]]:
    table_id_to_starter_chars = {}
    for starter_chars in starters_chars:
        starter_text = ''.join(map(lambda char: char['text'], starter_chars)).lower()
        table_id = table_starter_to_info[starter_text]['table_id']
        table_id_to_starter_chars[table_id] = starter_chars
    return table_id_to_starter_chars


def search_tables_boundaries_by_page(
        page_number_to_chars: Dict[int, List[dict]], table_starter_to_info: Dict[str, Dict], stoppers: List[str]
) -> Dict[int, Dict[str, Tuple[Decimal, Decimal]]]:
    page_number_to_tables_boundaries = {}
    for page_number, chars in page_number_to_chars.items():
        table_id_to_starter_chars = search_texts_by_regex_in_char_list(list(table_starter_to_info.values()), chars)
        stoppers_chars = search_texts_in_char_list(stoppers, chars)
        table_id_to_boundaries = search_tables_boundaries(table_id_to_starter_chars, stoppers_chars, chars)
        if table_id_to_boundaries:
            page_number_to_tables_boundaries[page_number] = table_id_to_boundaries
    return page_number_to_tables_boundaries


def make_tesseract_output(page_to_words, bank_name):
    columns = ['level', 'page_num', 'block_num', 'par_num', 'line_num', 'word_num', 'left', 'top', 'width', 'height',
               'conf', 'text']
    tesseract_like_dict = {}
    for page_number, words in page_to_words.items():
        for word_idx, word in enumerate(words):
            # Ignore vertical words only for santander|bsch
            if ((bank_name.lower() == 'santander|bsch') and word['upright']) or (bank_name.lower() != 'santander|bsch'):
                tesseract_like_dict[word_idx] = [
                    None, page_number, None, None, None, word_idx, word['x0'], word['top'],
                    (word['x1'] - word['x0']), (word['bottom'] - word['top']), None, word['text']
                ]
    return pd.DataFrame.from_dict(tesseract_like_dict,
                                  orient='index',
                                  columns=columns)


def is_new_line(prev_word: dict, word: dict, y_tolerance: float) -> bool:
    return (prev_word['bottom'] <= word['top']) \
        or ((prev_word['top'] - word['top']) > y_tolerance)


def make_str_from_words(words: List[dict]) -> str:
    if not words:
        return ''

    avg_word_height = sum(map(lambda word: word['bottom'] - word['top'], words)) / len(words)
    y_tolerance = avg_word_height / 3
    text = ''
    prev_word = None
    for word in words:
        if prev_word and is_new_line(prev_word, word, y_tolerance):
            text += '\n'
        text += ' ' + word['text']
        prev_word = word
    return text.strip()


def eq(val1, val2, epsilon):
    return abs(val1 - val2) < epsilon


def search_first_line_out_of_table(df_text_by_row):
    if df_text_by_row.shape[0] < 4:
        return df_text_by_row['row'].max() + 1

    start_row_idx = 3 if df_text_by_row.shape[0] > 4 else 2
    df = df_text_by_row.copy().iloc[start_row_idx:].reset_index(drop=True)
    df['y_distance'] = df['top'] - df['bottom'].shift(1)

    max_text_height = (df['bottom'] - df['top']).max()
    pre_formatted_df = df[df['y_distance'] > max_text_height * 4]
    first_row_out_of_table_from_whole_df = pre_formatted_df['row'].min()
    if np.isnan(first_row_out_of_table_from_whole_df):
        first_row_out_of_table_from_whole_df = df_text_by_row['row'].max() + 1

    df['y_distance_cummean'] = [
        df['y_distance'].iloc[0],
        *(df['y_distance'].iloc[1:].cumsum() / range(1, df.shape[0]))
    ]
    df['prev_y_distance_cummean'] = df['y_distance_cummean'].shift(1)

    df_post_table_text_text_by_row = df[
        ~df['y_distance'].isna()
        & ~df['prev_y_distance_cummean'].isna()
        & (df['y_distance'] > df['prev_y_distance_cummean'] * 2)
    ]
    first_row_out_of_table_from_partial_df = df_post_table_text_text_by_row['row'].min()
    if np.isnan(first_row_out_of_table_from_partial_df):
        first_row_out_of_table_from_partial_df = df['row'].max() + 1
    return min(first_row_out_of_table_from_whole_df, first_row_out_of_table_from_partial_df)


def make_table(df_orig: pd.DataFrame, bank_name, table_id):

    multiplier = 1.7
    metodo = "left"


    df = df_orig.copy()
    df = df[
        (df.conf != -1)]  # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
    df = df[(
                df.text != " ")]  # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
    df = df[(df.top != 0)]
    df = df[df.text.str.contains(
        '[A-Za-z0-9€$/]')]  # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura

    filas = [0]
    prev_top = df['top'][0]
    for top in df['top'][1:]:
        fila = filas[-1] + (0 if abs(prev_top - top) < 2 else 1)
        filas.append(fila)
        prev_top = top
    df[
        'fila'] = filas  # df[['block_num', 'par_num', 'line_num']].diff().any(axis=1).cumsum()  # obtenemos el numero de fila en que se encuentra cada palabra fijándonos en cuando hay cambio de bloque, parrafo o linea
    # df = df[df['fila'] < 16].reset_index(drop=True)
    # filas = [fila for fila in filas if fila < 16]
    df['bottom'] = df['top'] + df['height']
    df_text_by_row = df.groupby(['fila']).agg(
        text=('text', ' '.join),
        row=('fila', 'first'),
        top=('top', 'min'),
        bottom=('bottom', 'max')
    )
    first_row_out_of_table = search_first_line_out_of_table(df_text_by_row)
    post_text = '\n'.join(df_text_by_row[df_text_by_row['row'] >= first_row_out_of_table]['text'])
    df_text_by_row = df_text_by_row[df_text_by_row['row'] < first_row_out_of_table]
    df = df[df['fila'] < first_row_out_of_table]
    filas = [fila for fila in filas if fila < first_row_out_of_table]

    recipient_col = []
    if (bank_name.lower() == 'santander|bsch') and (table_id == 'avales'):
        recipients_row = df_text_by_row[df_text_by_row['text'].str.contains('^Destinatario:')]['row'].to_list()
        df_recipient_text_row = df_text_by_row[df_text_by_row['row'].isin(recipients_row)]
        if not df_recipient_text_row.empty:
            df_text_by_row_no_recipients = df_text_by_row[~df_text_by_row['row'].isin(recipients_row)]
            recipient_col = [
                (
                    df_recipient_text_row[df_recipient_text_row['row'] == row + 1]['text'].get(row + 1)
                    if ((row + 1) in recipients_row)
                    else None
                )
                for row in df_text_by_row_no_recipients['row'].to_list()
            ]
            df = df[~df['fila'].isin(recipients_row)]
            remaining_rows = sorted(list(set(df['fila'])))
            curr_row_to_new_row = {row: idx for idx, row in enumerate(remaining_rows)}
            df['fila'] = df['fila'].apply(lambda row: curr_row_to_new_row.get(row, row))
            filas = df['fila'].to_list()

    df['prev_fila'] = [-1, *filas[:-1]]
    df["right"] = df.left + df.width
    df['prev_right'] = df.groupby(['fila'])['right'].shift(
        1)  # [Decimal(0), *list(df['right'][:-1])] # df.groupby(['block_num', 'par_num', 'line_num'])['right'].shift(1)  # obtenemos el valor de right de la palabra anterior
    df['dif_respecto_previa'] = df.left - df.prev_right

    def cell_is_number(row):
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

    df['kind_of_char'] = df.apply(cell_is_number, axis=1)
    df['prev_kind_of_char'] = df.groupby(['fila'])['kind_of_char'].shift(1)

    def f_left(row):
        if Decimal.is_nan(Decimal(row['prev_right'])):
            val = "cambia"
        elif row['left'] > (Decimal(row['prev_right']) + Decimal(mean_char_width * multiplier)) or \
                (
                        (row['left'] > (Decimal(row['prev_right']) + Decimal(
                            mean_char_width * 1.15))) and  # TODO: review factor
                        (row['kind_of_char'] != row['prev_kind_of_char'])
                ):
            val = "cambia"
        else:
            val = "sigue"
        return val

    def f_right(row):
        if row['prev_fila'] < row['fila']:
            return 'cambia'
        if row['right'] < (row['next_left'] + Decimal(mean_char_width * multiplier)):
            val = "cambia"
        else:
            val = "sigue"
        return val

    df_sin_primera_fila = df[df['fila'] != 0]
    if df_sin_primera_fila.empty:
        df_sin_primera_fila = df
    mean_char_width = (df_sin_primera_fila.width / df_sin_primera_fila.text.str.len()).mean()
    median_char_width = (df_sin_primera_fila.width / df_sin_primera_fila.text.str.len()).median()
    df["custom_width"] = median_char_width * df.text.str.len()

    if metodo == "left":
        df['cambia'] = df.apply(f_left,
                                axis=1)  # columna "cambia" contendrá el valor cambia, si la distancia de left con respecto de right de la anterior palabra es mayor que el ancho medio de caracter multiplicado por "multiplier"
        df.loc[pd.isna(
            df.prev_right), 'cambia'] = "cambia"  # tendremos nan en las primeras palabras de cada fila/parrafo, ya que no tienen una palabra anterior. Las reemplazamos por cambia
    elif metodo == "right":
        df['cambia'] = df.apply(f_right, axis=1)
    df.loc[(df['cambia'] == 'sigue') & df['text'].str.strip().str.lower().isin(currencies), 'cambia'] = 'cambia'
    df.loc[
        (df['cambia'] == 'sigue') & df['text'].shift(1).str.strip().str.lower().isin(currencies), 'cambia'] = 'cambia'

    df1 = df.copy()
    df = df[(
                df.cambia == "cambia")]  # nos quedamos unicamente con las filas "cambia" que son las que interesan para buscar los límites de cada columna

    def align(df, colname):
        beginings = df.groupby('fila')['left'].apply(list).tolist()
        beginings_txts = df.groupby('fila')[colname].apply(list).tolist()

        num_col = max([len(i) for i in beginings])

        # Get longest row as a reference, and others will be matched by similarity from longest row.
        index_longest_list = max(enumerate(beginings), key=lambda tup: len(tup[1]))[0]

        def distance(x, y):
            return abs(x - y)

        aligned_list = np.full((len(beginings), num_col), np.nan)
        aligned_list_texts = np.full((len(beginings), num_col), None)
        reference = beginings[index_longest_list]
        # print("index_longest_list: {}".format(index_longest_list))

        for row_pos, (line, txt_line) in enumerate(zip(beginings, beginings_txts)):
            for start, text in zip(line, txt_line):
                distances = []
                for col_pos, j in enumerate(reference):
                    distances.append(distance(start, j))
                index = np.argmin(distances)
                previous_value = aligned_list[row_pos, index]
                if np.isnan(aligned_list[row_pos, index]):  # si la posicion esta libre, ponemos el de menor distancia
                    aligned_list[row_pos, index] = start
                    aligned_list_texts[row_pos, index] = text
                else:  # si la posicion esta ocupada, elejimos el menor de las dos alternativas
                    if start < previous_value:
                        aligned_list[row_pos, index] = start
                        aligned_list_texts[row_pos, index] = text

        return aligned_list, aligned_list_texts

    aligned_list, aligned_list_texts = align(df, "text")

    df = pd.DataFrame(aligned_list)
    cut_list = df.min(axis=0).tolist()
    cut_list = [Decimal(cut) for cut in cut_list]
    cut_list.append((df1['left'] + df1['width']).max())

    df_tmp = df1.copy()
    for i in range(
            len(aligned_list)):  # esto es para quitar posibles titulos de tabla y cabeceras, y no considerarlos al añadir o desplazar cortes de columna. Porque sino se va a la mierda
        non_na = np.count_nonzero(~np.isnan(aligned_list[i]))
        if non_na < 2:  # si tiene menos de 4 columnas se entiende que es el titulo, y entonces quitamos toda esa fila, y la siguiente, que son las cabeceras
            df_tmp = df_tmp[df_tmp["fila"] > i]
            continue
        else:
            df_tmp = df_tmp[df_tmp["fila"] > i]
            break

    for index, row in df_tmp.iterrows():  # CORTES ADICIONALES: añadimos cortes donde encuentre una palabra con "cambia"
        for ix, (cut, next_cut) in enumerate(zip(cut_list[:-1], cut_list[1:])):
            if ((row['left'] > cut) or eq(row['left'], cut, EPSILON)) \
                    and ((row['left'] < next_cut) and not eq(row['left'], next_cut, EPSILON)) \
                    and row["cambia"] == "cambia":
                if (row["left"] > (cut + 300)) \
                        and not eq(row["left"], (cut + 300),
                                   EPSILON):  # TODO: ojo a esto, comentarlo con Oscar y que lo valide
                    cut_list.insert(ix + 1, row["left"])
    cut_list02 = cut_list.copy()
    for index, row in df_tmp.iterrows():  # desplazaremos cortes de columna a la derecha si cortan otras palabras
        for ix, (cut, next_cut) in enumerate(zip(cut_list[:-1], cut_list[1:])):
            if ((row['left'] > cut) or eq(row['left'], cut, EPSILON)) \
                    and ((row['left'] < next_cut) and not eq(row['left'], next_cut, EPSILON)):
                if (row.right > next_cut) \
                        and not eq(row.right, next_cut, EPSILON):
                    cut_list[ix + 1] = row.right

    # proceso en coordenada y
    mean_char_height = df1.height.mean()
    gb_fila = df1.groupby('fila').agg({'top': 'min'}).rename(columns={'top': 'min_top'})
    gb_fila = gb_fila.sort_values('min_top')
    gb_fila["prev_top"] = gb_fila.shift(1)
    gb_fila["dif_vs_upper_top"] = gb_fila["min_top"] - gb_fila["prev_top"]
    gb_fila = gb_fila[gb_fila.dif_vs_upper_top > (mean_char_height * 1.33)]
    vertical_cut_list = gb_fila.min_top.tolist()
    vertical_cut_list.insert(0, df_orig['top'].min())  # vertical_cut_list.insert(0, 0)
    vertical_cut_list.append((df1['top'] + df1['height']).max())

    tabla = pd.DataFrame(None, index=[n for n in range(df1['fila'].max() + 1)],
                         columns=[n for n in range(len(cut_list) + 1)])
    for index, row in df1.iterrows():
        for ix, (cut, next_cut) in enumerate(zip(cut_list[:-1], cut_list[1:])):
            for ix2, (verti_cut, next_verti_cut) in enumerate(zip(vertical_cut_list[:-1], vertical_cut_list[1:])):
                if (eq(row['left'], cut, EPSILON) or (row['left'] > cut)) \
                        and ((row['left'] < next_cut) and not eq(row['left'], next_cut, EPSILON)) \
                        and (eq(row['top'], verti_cut, EPSILON) or (row['top'] > verti_cut)) \
                        and ((row['top'] < next_verti_cut) and not eq(row['top'], next_verti_cut, EPSILON)):
                    # print(tabla.shape, row["fila"], ix)
                    if pd.isna(tabla.iloc[row["fila"], ix]):
                        tabla.iloc[row["fila"], ix] = row.text
                    else:
                        prev_content = tabla.iloc[row["fila"], ix]
                        tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'

    tabla = tabla.dropna(axis=1, how='all')
    if recipient_col:
        tabla['destinatarios'] = recipient_col
    return tabla, None, post_text


def search_index_after_headers(table: pd.DataFrame, table_headers: list) -> int:
    headers = set(val.strip().lower() for val in table_headers)
    max_matches = 0
    index_after_headers = 0
    for idx, row in table.iterrows():
        row_set = set(str(val).strip().lower() for val in row)
        if (matches := len(headers & row_set)) > max_matches:
            max_matches = matches
            index_after_headers = idx + 1
    return index_after_headers


def fix_words(table_words: Iterable[dict]) -> List[dict]:
    fixed_table_words = []
    for word_info in table_words:
        word_info['text'] = resolve_cid_chars(word_info['text'])
        fixed_table_words.append(word_info)
    return fixed_table_words


def find_n_row(row: int, words: List[dict]) -> List[dict]:
    words_by_row = group_chars_by_row(words)
    if (row - 1) >= len(words_by_row):
        return []
    return words_by_row[row - 1]


def proccess_non_table_section(
        page_number_to_chars: Dict[int, List[dict]],
        page_number_to_words: Dict[int, List[dict]],
        table_starter_to_info: Dict[str, Dict],
        stoppers: List[str],
        bank_name: str,
        page_width: int,
        post_table_name: Optional[str],
        last_table_id_used: Optional[str]
) -> Tuple[str, Optional[str]]:
    page_number_to_tables_boundaries = search_tables_boundaries_by_page(page_number_to_chars, table_starter_to_info,
                                                                        stoppers)
    if (last_table_id_used == 'informacion_de_intervinientes') and (not page_number_to_tables_boundaries) and (
            bank_name.lower() == 'santander|bsch'):
        page_number, words = list(page_number_to_words.items())[0]
        third_row_words = find_n_row(4, words)
        min_y = 0
        if third_row_words:
            min_y = max(w['top'] for w in third_row_words)
        max_y = max([w['bottom'] for words in page_number_to_words.values() for w in words] + [0])
        page_number_to_tables_boundaries = {page_number: {'informacion_de_intervinientes': (min_y, max_y)}}
    if (not page_number_to_tables_boundaries.values()) and (bank_name.lower() == 'bbva') and (
            last_table_id_used == 'observaciones'):
        max_y = max([w['bottom'] for words in page_number_to_words.values() for w in words] + [0])
        page_number = next(iter(page_number_to_words.keys()))
        if max_y > 0:
            page_number_to_tables_boundaries[page_number] = {'observaciones': (0, max_y)}

    full_text = ''
    for page_number, tables_boundaries in page_number_to_tables_boundaries.items():
        prev_top, prev_bottom = 0, 0
        words = page_number_to_words[page_number]
        y_sorted_table_boundaries = sorted(tables_boundaries.items(), key=lambda item: item[1])
        last_table_id_used = y_sorted_table_boundaries[-1][0]
        for table_id, (top, bottom) in y_sorted_table_boundaries:
            prev_words = filter(lambda word: (word['top'] >= prev_bottom) and (word['bottom'] <= top), words)
            table_words = filter(lambda word: (word['top'] >= top) and (word['bottom'] <= bottom), words)
            fixed_table_words = fix_words(table_words)
            df = make_tesseract_output({page_number: fixed_table_words}, bank_name)
            if table_parsers := custom_table_parsers.get(bank_name, {}).get(table_id):
                table, prev_table_text, post_table_text = apply_correct_parser(table_parsers, df, float(page_width),
                                                                               tables_info[bank_name][
                                                                                   table_id])  # table_parser(df, tables_info[bank_name][table_id])
                table_headers = table.columns
            else:
                table, prev_table_text, post_table_text = make_table(df, bank_name, table_id)
                table_headers = tables_info.get(bank_name.lower(), {}) \
                                    .get(table_id, {}) \
                                    .get('col_name_to_info', {}).keys() or [
                                    f'table with id {table_id} in bank {bank_name} not found']
            prev_text = make_str_from_words(list(prev_words))  # ' '.join(map(lambda word: word['text'], prev_words))
            table_name = tables_info.get(bank_name.lower(), {}) \
                .get(table_id, {}) \
                .get('table_name', f'table with id {table_id} in bank {bank_name} not found')
            headers_csv_like = ';'.join(table_headers)
            index_after_headers = search_index_after_headers(table, table_headers)
            table_without_headers = table.iloc[index_after_headers:]
            post_formatter = table_to_postformatter.get(bank_name, {}).get(table_id)
            if post_formatter:
                table_without_headers = post_formatter(table_without_headers)
                headers_csv_like = ';'.join(table_without_headers.columns)
            if post_table_name:
                table_name += f'_{post_table_name}'
            table_csv_like = f'[{table_name}]\n[{headers_csv_like}]\n' \
                             + table_without_headers.to_csv(sep=';', index=False, header=False) \
                             + f'[fin tabla {table_name}]'
            if prev_table_text:
                table_csv_like = f'{prev_table_text}\n{table_csv_like}'
            if post_table_text:
                table_csv_like = f'{table_csv_like}\n{post_table_text}'
            full_text += f'{prev_text}\n{table_csv_like}\n'
            prev_top, prev_bottom = top, bottom
        post_words = filter(lambda word: word['top'] >= prev_bottom, words)
        post_text = make_str_from_words(list(post_words))
        full_text += f'{post_text}\n'
    return (
        full_text or make_str_from_words(reduce(operator.iconcat, page_number_to_words.values(), [])),
        last_table_id_used
    )
