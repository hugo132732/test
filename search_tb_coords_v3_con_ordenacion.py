import re
import json
import pandas as pd
from PIL import Image
import cv2
import pytesseract
import numpy as np
import os
import glob
from deskew import deskew
from text_localization import text_localization
from table_formatter import ScannedTableFormatter
from functools import cmp_to_key
from table_parser import ScanSabadellAuthSignsTableParser


with open('Utils/currencies.json', 'r') as fp:
    currencies = json.load(fp)['currencies']


def custom_df_sort_with_tolerance_in_y(df, y_tolerance):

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


def fromTbImageToDF(path, metodo, multiplier, verbose, df_orig, banco):
    img = cv2.imread(path, 0)
    rgb = cv2.cvtColor(img,cv2.COLOR_GRAY2RGB)
    filename = os.path.split(path)[-1]
    path = os.path.dirname(path)
    img, _ = deskew(img, verbose=False)
    _, img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    df_orig = pytesseract.image_to_data(img,
                                         lang="spa+eng",
                                         config="--psm 4",
                                         output_type=pytesseract.Output.DICT)

    located_img = text_localization(df_orig, image=rgb, min_conf=-1)
    folder = os.path.join(path, "textos_localizados")
    if not os.path.exists(folder):
        os.makedirs(folder)
    cv2.imwrite(os.path.join(folder, filename), located_img)

    df_orig = pd.DataFrame(df_orig)



    df = df_orig.copy()

    # TODO hay que ordenar el dataframe de estadisticas tesseract
    ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False).agg({'top': 'min',
                                                                                        'left': 'min'}).rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
    df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
    # ordenar por top_by_line, left_by_line, word_num
    # df = df.sort_values(['top_by_line', 'left_by_line', 'word_num'], ascending=[True, True, True])
    y_tolerance = df_orig[df['text'].str.len() > 2]['height'].mean() // 3
    df = custom_df_sort_with_tolerance_in_y(df, y_tolerance)

    df = df[(df.conf != -1)] # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
    df = df[(df.text != " ")] # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
    df = df[(df.top != 0)]
    df = df[df.text.str.contains('[A-Za-z0-9€$/]')] # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura

    # TODO: the range of 30 doesn't work weel for all inputs
    # avg_height = df['height'].mean()
    df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > 30  # TODO CAMBIAR ESTO POR UN VALOR EXTRAIDO DE LA ALTURA MEDIA DE CARACTER
    any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
    df['fila'] = (df['prev_top_change'] & any_BPL).cumsum() # obtenemos el numero de fila en que se encuentra cada palabra fijándonos en cuando hay cambio de bloque, parrafo o linea
    #TODO: remove destinatario if exists
    df_text_by_row = df.groupby('fila').agg(text=('text', ' '.join), row=('fila', 'first'))

    if banco.lower() == 'sabadell' \
            and 'firmas autorizadas' in df_text_by_row[df_text_by_row['row'] == 0]['text'].reset_index(drop=True).get(0, '').lower():
        return ScanSabadellAuthSignsTableParser.parse(df_orig)

    recipient_col = []
    if banco.lower() in ('santander', 'bsch', 'santander|bsch') \
            and ('Avales' in df_text_by_row[df_text_by_row['row'] == 0]['text'].reset_index(drop=True).get(0, '')
                 or 'Avales' in df_text_by_row[df_text_by_row['row'] == 1]['text'].reset_index(drop=True).get(0, '')):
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


    # mean_char_width = (df.width / df.text.str.len()).mean()
    # median_char_width = (df.width / df.text.str.len()).median()
    # df["custom_width"] = median_char_width * df.text.str.len()
    df["right"] = df.left + df.width
    df['prev_right'] = df.groupby(['fila'])['right'].shift(1)  # obtenemos el valor de right de la palabra anterior
    df['dif_respecto_previa'] = df.left - df.prev_right
    # df['next_left'] = df.groupby(['block_num', 'par_num', 'line_num'])['left'].shift(-1) # obtenemos el valor de right de la palabra anterior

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
        if row['left'] > (row['prev_right'] + mean_char_width * multiplier) or\
                (
                        (row['left'] > (row['prev_right'] + mean_char_width * 1.15)) and
                        (row['kind_of_char'] > row['prev_kind_of_char'])
                ):
            val = "cambia"
        else:
            val = "sigue"
        return val

    def f_right(row):
        if row['right'] < (row['next_left'] + mean_char_width * multiplier):
            val = "cambia"
        else:
            val = "sigue"
        return val




    df_sin_primera_fila = df[df['fila'] != 0]
    mean_char_width = (df_sin_primera_fila.width / df_sin_primera_fila.text.str.len()).mean()
    median_char_width = (df_sin_primera_fila.width / df_sin_primera_fila.text.str.len()).median()
    df["custom_width"] = median_char_width * df.text.str.len()

    if metodo == "left":
        df['cambia'] = df.apply(f_left, axis=1) # columna "cambia" contendrá el valor cambia, si la distancia de left con respecto de right de la anterior palabra es mayor que el ancho medio de caracter multiplicado por "multiplier"
        df.loc[pd.isna(df.prev_right), 'cambia'] = "cambia"  # tendremos nan en las primeras palabras de cada fila/parrafo, ya que no tienen una palabra anterior. Las reemplazamos por cambia
    elif metodo == "right":
        df['cambia'] = df.apply(f_right, axis=1)
        # df.loc[pd.isna(df.next_left), 'cambia'] = "sigue"
    df.loc[(df['cambia'] == 'sigue') & df['text'].str.strip().str.lower().isin(currencies), 'cambia'] = 'cambia'
    df.loc[(df['cambia'] == 'sigue') & df['text'].shift(1).str.strip().str.lower().isin(currencies), 'cambia'] = 'cambia'

    df1 = df.copy()
    df1["caracter_medio"] = mean_char_width

    df = df[(df.cambia == "cambia")]  # nos quedamos unicamente con las filas "cambia" que son las que interesan para buscar los límites de cada columna
    total_filas = max(df.fila)+1
    total_columnas = df.groupby(["fila"]).size().max() # estimamos el numero de columnas basandonos en el numero de palabras "cambia" que hay en cada fila, y despues nos quedamos con el maximo


    if verbose:
        folder = os.path.join(path, "estadisticas_tesseract")
        if not os.path.exists(folder):
            os.makedirs(folder)
        nom_excel = filename[:-4] + "tess_stats.xlsx"
        df1.to_excel(os.path.join(folder, nom_excel))



    def intento_quitar_cabeceras(df, n, beginings):
        # for i in range(n):  # esto es para quitar posibles titulos de tabla y cabeceras, y no considerarlos al añadir o desplazar cortes de columna. Porque sino se va a la mierda
        for i in range(len(beginings)):
            non_na = np.count_nonzero(~np.isnan(beginings[i]))
            if non_na < 2: # si tiene menos de 2 columnas se entiende que es el titulo, y entonces quitamos toda esa fila, y la siguiente, que son las cabeceras
                df = df[df["fila"] > (i)]
                continue
            else:
                df = df[df["fila"] > (i)]
                break
        return df

    # df = intento_quitar_cabeceras(df, total_filas)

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
        print("index_longest_list: {}".format(index_longest_list))

        for row_pos, (line, txt_line) in enumerate(zip(beginings,beginings_txts)):
            for start, text in zip(line, txt_line):
                distances = []
                for col_pos, j in enumerate(reference):
                    distances.append(distance(start, j))
                index = np.argmin(distances)
                previous_value = aligned_list[row_pos, index]
                if np.isnan(aligned_list[row_pos, index]): # si la posicion esta libre, ponemos el de menor distancia
                    aligned_list[row_pos, index] = start
                    aligned_list_texts[row_pos, index] = text
                else:  # si la posicion esta ocupada, elejimos el menor de las dos alternativas
                    if start < previous_value:
                        aligned_list[row_pos, index] = start
                        aligned_list_texts[row_pos, index] = text

        print(aligned_list)
        return aligned_list, aligned_list_texts

    df = df[df.fila > 0]
    aligned_list, aligned_list_texts = align(df, "text")

    cut_list_df = pd.DataFrame(aligned_list)
    cut_list = cut_list_df.min(axis=0).tolist()
    cut_list = [int(cut) for cut in cut_list]
    cut_list.append(img.shape[1])

    df_tmp = df1.copy()
    df_tmp = intento_quitar_cabeceras(df_tmp, total_filas, aligned_list)



    cut_list01 = cut_list.copy()
    for index, row in df_tmp.iterrows():  # CORTES ADICIONALES: añadimos cortes donde encuentre una palabra con "cambia"
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            if (row['left'] >= cut) and (row['left'] < next_cut) and row["cambia"] == "cambia":
                if row["left"] > (cut + 300): # TODO: ojo a esto, comentarlo con Oscar y que lo valide. La idea es que no te meta un corte, recién empezada la columna porque se encuentra la primera palabra que siempre será 'cambia'
                    cut_list.insert(ix+1, row["left"])

    cut_list02 = cut_list.copy()
    for index, row in df_tmp.iterrows(): # desplazaremos cortes de columna a la derecha si cortan otras palabras
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            if (row['left'] >= cut) and (row['left'] < next_cut) and (row['right'] < next_cut):
                if row.right > next_cut:
                    cut_list[ix+1] = row.right

    # # proceso en coordenada y
    # mean_char_height = df1.height.mean()
    # gb_fila = df1.groupby('fila').agg({'top': 'min'}).rename(columns={'top': 'min_top'})
    # gb_fila = gb_fila.sort_values('min_top')
    # gb_fila["prev_top"] = gb_fila.shift(1)
    # gb_fila["dif_vs_upper_top"] = gb_fila["min_top"] - gb_fila["prev_top"]
    # gb_fila = gb_fila[gb_fila.dif_vs_upper_top > (mean_char_height * 1.33)]
    # vertical_cut_list = gb_fila.min_top.tolist()
    # vertical_cut_list.insert(0,0)
    # vertical_cut_list.append(img.shape[0])
    # total_filas_v2 = len(vertical_cut_list)

    if verbose:
        # Pintar lineas

        # pintar verticales
        y1 = 0
        y2 = img.shape[0]
        img_ori = img.copy()
        img_ori = cv2.cvtColor(img_ori,cv2.COLOR_GRAY2RGB)
        for x in cut_list:
            cv2.line(img_ori, (x, y1), (x, y2), (0, 0, 255), 4)

        # # pintar horizontales
        # x1 = 0
        # x2 = img.shape[1]
        # for y in vertical_cut_list:
        #     cv2.line(img_ori, (x1, y), (x2, y), (0, 0, 255), 4)

        # Image.fromarray(img_ori).show()
        folder = os.path.join(path, "cortes_columnas")
        if not os.path.exists(folder):
            os.makedirs(folder)
        cv2.imwrite(os.path.join(folder, filename), img_ori)

    # # proceso para meter los datos en tabla teniendo en cuenta columnas y filas. proceso horizontal + vertical
    # tabla = pd.DataFrame(None, index=[n for n in range(total_filas_v2)], columns=[n for n in range(total_columnas+2)])
    # for index, row in df1.iterrows():
    #     for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
    #         for ix2, (verti_cut, next_verti_cut) in enumerate(zip(vertical_cut_list, vertical_cut_list[1:])):
    #             if (row['left'] >= cut) and (row['left'] < next_cut) and (row['top'] >= verti_cut) and (row['top'] < next_verti_cut):
    #                 if pd.isna(tabla.iloc[row["fila"], ix]):
    #                     tabla.iloc[row["fila"], ix] = row.text
    #                 else:
    #                     prev_content = tabla.iloc[row["fila"], ix]
    #                     tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'

    # proceso teniendo en cuenta solo el eje X
    # tabla = pd.DataFrame(None, index=[n for n in range(total_filas)], columns=[n for n in range(total_columnas+2)])
    df1 = df1.reset_index(drop=True)
    tabla = pd.DataFrame(None, index=[n for n in range(df1['fila'].max() + 1)], columns=[n for n in range(len(cut_list) + 1)])
    available_idxs = set(df1.index)
    used_idxs = set()
    for index, row in df1.iterrows():
        if index in used_idxs:
            continue
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            if (row['left'] >= cut) and (row['left'] < next_cut):
                if (index in available_idxs) and pd.isna(tabla.iloc[row["fila"], ix]):
                    tabla.iloc[row["fila"], ix] = row.text
                    available_idxs.remove(index)
                    used_idxs.add(index)
                elif index in available_idxs:
                    prev_content = tabla.iloc[row["fila"], ix]
                    tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'
                    available_idxs.remove(index)
                    used_idxs.add(index)
                # else:
                #     if row["cambia"] == "sigue":
                #         prev_content = tabla.iloc[row["fila"], ix]
                #         tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'
                #     elif row["cambia"] == "cambia":
                #         tabla.iloc[row["fila"], ix+1] = row.text

    tabla = tabla.dropna(axis=0, how='all')
    tabla = tabla.dropna(axis=1, how='all')
    if recipient_col:
        tabla['destinatarios'] = recipient_col
    print(tabla)
    nom_excel = filename[:-4] + ".xlsx"
    folder = os.path.join(path, "tablas_out")
    if not os.path.exists(folder):
        os.makedirs(folder)
    tabla.to_excel(os.path.join(folder, nom_excel))

    min_idx_in_table = min(used_idxs)
    max_idx_in_table = max(used_idxs)
    prev_idxs = list(filter(lambda idx: idx < min_idx_in_table, available_idxs))
    post_idxs = list(filter(lambda idx: idx > max_idx_in_table, available_idxs))
    prev_text = ' '.join(df1.iloc[prev_idxs]['text'])
    post_text = ' '.join(df1.iloc[post_idxs]['text'])
    return ScannedTableFormatter.format_table(tabla, banco), prev_text, post_text
