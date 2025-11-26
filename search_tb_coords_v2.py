import pandas as pd
from PIL import Image
import cv2
import pytesseract
import numpy as np
import os
import glob
from text_localization import text_localization

# df.to_excel(r'C:\Users\cvalientec\Documents\oesia\20201118_kpmg_cartas\080.01.kpmg.cee_ocr\excels\test3.xlsx')
folder_path = r'C:/Users/cvalientec/Documents/oesia/20201118_kpmg_cartas/feedback validadores/pruebas_psm_para_tabla_estadisticas/'

total_archivos = glob.glob(f'{folder_path}*.png')
for path in total_archivos:
    img = cv2.imread(path)
    filename = os.path.split(path)[-1]
    path = os.path.dirname(path)

    df_orig = pytesseract.image_to_data(img,
                                                 lang="spa+eng",
                                                 config="--psm 4",
                                                 output_type=pytesseract.Output.DICT)

    located_img = text_localization(df_orig, image=img.copy(), min_conf=-1)
    cv2.imwrite(os.path.join(path, "contours_images", filename), located_img)

    df_orig = pd.DataFrame(df_orig)

    multiplier = 1.7
    metodo = "left"

    columnas_origen = df_orig.columns

    df = df_orig.copy()
    df = df[(df.conf != -1)] # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
    df = df[(df.text != " ")] # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
    df = df[(df.top != 0)]
    df = df[df.text.str.contains('[A-Za-z0-9€$/]')] # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura

    # mean_char_width = (df.width / df.text.str.len()).mean()
    # median_char_width = (df.width / df.text.str.len()).median()
    # df["custom_width"] = median_char_width * df.text.str.len()
    df["right"] = df.left + df.width
    df['prev_right'] = df.groupby(['block_num', 'par_num', 'line_num'])['right'].shift(1)  # obtenemos el valor de right de la palabra anterior
    df['dif_respecto_previa'] = df.left - df.prev_right
    # df['next_left'] = df.groupby(['block_num', 'par_num', 'line_num'])['left'].shift(-1) # obtenemos el valor de right de la palabra anterior

    def f_left(row):
        if row['left'] > (row['prev_right'] + mean_char_width * multiplier):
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




    df['fila'] = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1).cumsum() # obtenemos el numero de fila en que se encuentra cada palabra fijándonos en cuando hay cambio de bloque, parrafo o linea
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

    total_filas = max(df.fila)+1
    total_columnas = df.groupby(["fila"]).size().max() # estimamos el numero de columnas basandonos en el numero de palabras "cambia" que hay en cada fila, y despues nos quedamos con el maximo

    df1 = df.copy()
    nom_excel = filename[:-4] + "tess_stats.xlsx"
    df1.to_excel(os.path.join(path, "estadisticas_tesseract", nom_excel))

    df = df[(df.cambia == "cambia")] # nos quedamos unicamente con las filas "cambia" que son las que interesan para buscar los límites de cada columna
    name_cols_temp = df.columns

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

    aligned_list, aligned_list_texts = align(df, "text")

    df = pd.DataFrame(aligned_list)
    cut_list = df.min(axis=0).tolist()
    cut_list = [int(cut) for cut in cut_list]
    cut_list.append(img.shape[1])





    df_tmp = df1.copy()
    for i in range(len(aligned_list)):  # esto es para quitar posibles titulos de tabla y cabeceras, y no considerarlos al añadir o desplazar cortes de columna. Porque sino se va a la mierda
        non_na = np.count_nonzero(~np.isnan(aligned_list[i]))
        if non_na < 4: # si tiene menos de 4 columnas se entiende que es el titulo, y entonces quitamos toda esa fila, y la siguiente, que son las cabeceras
            df_tmp = df_tmp[df_tmp["fila"] > (i+1)]
            continue
        else:
            df_tmp = df_tmp[df_tmp["fila"] > (i + 1)]
            break
    cut_list01 = cut_list.copy()
    for index, row in df_tmp.iterrows():  # CORTES ADICIONALES: añadimos cortes donde encuentre una palabra con "cambia"
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            if (row['left'] >= cut) and (row['left'] < next_cut) and row["cambia"] == "cambia":
                if row["left"] > (cut + 300): # TODO: ojo a esto, comentarlo con Oscar y que lo valide
                    cut_list.insert(ix+1, row["left"])
    cut_list02 = cut_list.copy()
    for index, row in df_tmp.iterrows(): # desplazaremos cortes de columna a la derecha si cortan otras palabras
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            if (row['left'] >= cut) and (row['left'] < next_cut):
                if row.right > next_cut:
                    cut_list[ix+1] = row.right

    # proceso en coordenada y
    mean_char_height = df1.height.mean()
    gb_fila = df1.groupby('fila').agg({'top': 'min'}).rename(columns={'top': 'min_top'})
    gb_fila = gb_fila.sort_values('min_top')
    gb_fila["prev_top"] = gb_fila.shift(1)
    gb_fila["dif_vs_upper_top"] = gb_fila["min_top"] - gb_fila["prev_top"]
    gb_fila = gb_fila[gb_fila.dif_vs_upper_top > (mean_char_height * 1.33)]
    vertical_cut_list = gb_fila.min_top.tolist()
    vertical_cut_list.insert(0,0)
    vertical_cut_list.append(img.shape[0])
    total_filas_v2 = len(vertical_cut_list)




    # Pintar lineas
    # pintar verticales
    y1 = 0
    y2 = img.shape[0]
    # img_rgb = cv2.cvtColor(img,cv2.COLOR_GRAY2RGB)
    img_ori = img.copy()
    for x in cut_list:
        cv2.line(img_ori, (x, y1), (x, y2), (0, 0, 255), 4)
    # pintar horizontales
    x1 = 0
    x2 = img.shape[1]
    for y in cut_list:
        cv2.line(img_ori, (x1, y), (x2, y), (0, 0, 255), 4)

    # Image.fromarray(img_ori).show()
    cv2.imwrite(os.path.join(path, "img_out", filename), img_ori)

    # proceso para meter los datos en tabla teniendo en cuenta columnas
    tabla = pd.DataFrame(None, index=[n for n in range(total_filas_v2)], columns=[n for n in range(total_columnas+2)])
    for index, row in df1.iterrows():
        for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
            for ix2, (verti_cut, next_verti_cut) in enumerate(zip(vertical_cut_list, vertical_cut_list[1:])):
                if (row['left'] >= cut) and (row['left'] < next_cut) and (row['top'] >= verti_cut) and (row['top'] < verti_cut):
                    if pd.isna(tabla.iloc[row["fila"], ix]):
                        tabla.iloc[row["fila"], ix] = row.text
                    else:
                        prev_content = tabla.iloc[row["fila"], ix]
                        tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'

    ## proceso teniendo en cuenta solo el eje X
    # tabla = pd.DataFrame(None, index=[n for n in range(total_filas)], columns=[n for n in range(total_columnas+2)])
    # for index, row in df1.iterrows():
    #     for ix, (cut, next_cut) in enumerate(zip(cut_list, cut_list[1:])):
    #         if (row['left'] >= cut) and (row['left'] < next_cut):
    #             if pd.isna(tabla.iloc[row["fila"], ix]):
    #                 tabla.iloc[row["fila"], ix] = row.text
    #             else:
    #                 prev_content = tabla.iloc[row["fila"], ix]
    #                 tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'
    #             # else:
    #             #     if row["cambia"] == "sigue":
    #             #         prev_content = tabla.iloc[row["fila"], ix]
    #             #         tabla.iloc[row["fila"], ix] = f'{prev_content} {row.text}'
    #             #     elif row["cambia"] == "cambia":
    #             #         tabla.iloc[row["fila"], ix+1] = row.text

    tabla = tabla.dropna(axis=1, how='all')
    print(tabla)
    nom_excel = filename[:-4] + ".xlsx"
    tabla.to_excel(os.path.join(path, "tablas_out", nom_excel))








