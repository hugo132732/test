import pandas as pd
from PIL import Image
import cv2
import pytesseract

filename = r'/transformed_pngs/CCELETTER0254513_BBVA/CCELETTER0254513_BBVA_pag04/001-table.png'
img = cv2.imread(filename)

df_orig = pytesseract.image_to_data(img,
                                             lang="spa",
                                             config="--psm 4",
                                             output_type=pytesseract.Output.DICT)

df_orig = pd.DataFrame(df_orig)
tolerance = 250
multiplier = 1.25
metodo = "left"

# df_orig = pd.read_excel(r'C:\Users\cvalientec\Documents\oesia\20201118_kpmg_cartas\080.01.kpmg.cee_ocr\excels\CCELETTER0254513_BBVA_pag04_001-table psm6 spaces 1.xlsx', engine="openpyxl")
columnas_origen = df_orig.columns

df = df_orig.copy()
df = df[(df.conf != -1)] # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
df = df[(df.text != " ")] # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
df = df[df.text.str.contains('[A-Za-z0-9€$/]')] # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura

mean_char_width = (df.width / df.text.str.len()).mean()
median_char_width = (df.width / df.text.str.len()).median()
df["custom_width"] = median_char_width * df.text.str.len()
df["right"] = df.left + df.custom_width
df['prev_right'] = df.groupby(['block_num', 'par_num', 'line_num'])['right'].shift(1) # obtenemos el valor de right de la palabra anterior
df['next_left'] = df.groupby(['block_num', 'par_num', 'line_num'])['left'].shift(-1) # obtenemos el valor de right de la palabra anterior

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

if metodo == "left":
    df['cambia'] = df.apply(f_left, axis=1) # columna "cambia" contendrá el valor cambia, si la distancia de left con respecto de right de la anterior palabra es mayor que el ancho medio de caracter multiplicado por "multiplier"
    df.loc[pd.isna(df.prev_right), 'cambia'] = "cambia"  # tendremos nan en las primeras palabras de cada fila/parrafo, ya que no tienen una palabra anterior. Las reemplazamos por cambia
elif metodo == "right":
    df['cambia'] = df.apply(f_right, axis=1)
    # df.loc[pd.isna(df.next_left), 'cambia'] = "sigue"


df['fila'] = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1).cumsum()+1 # obtenemos el numero de fila en que se encuentra cada palabra fijándonos en cuando hay cambio de bloque, parrafo o linea
total_filas = max(df.fila)
total_columnas = df.groupby(["fila"]).size().max() # estimamos el numero de columnas basandonos en el numero de palabras "cambia" que hay en cada fila, y despues nos quedamos con el maximo

df['dif_crespecto_previa'] = df.left - df.prev_right

df1 = df.copy()

df = df[(df.cambia == "cambia")] # nos quedamos unicamente con las filas "cambia" que son las que interesan para buscar los límites de cada columna
name_cols_temp = df.columns

def buscar_similares(df, by="left", threshold=0.45, tolerance=250): # TODO: poner aqui metodo en lugar de "left", despues de probar que va bien el metodo right
    """
    :param df:
    :param by: se buscan textos alineados a left o right
    :param threshold: porcentaje de filas necesarias que caen dentro del rango para considerar que es una columna
    :param tolerance: el margen de ancho que se da para buscar grupos de columnas
    :return: dataframe con los matches, y dataframe con los que han quedado sin asignar
    """
    # num_filas = df["fila"].nunique()
    df["column_temp"] = df[by] // tolerance  # nos devuelve el numero de columna para unas columnas de ancho teórico de "tolerance
    df = pd.merge(df, df.groupby(["column_temp"]).size().reset_index(name='counts'), on="column_temp")  # contamos el numero de palabras cuyo inicio cae en el corte de column
    # cuantas mas haya, se entiende que más probable es que sea un corte de columna
    selection = df[(df.counts > (total_filas * threshold))]
    df = df.drop(selection.index)

    return selection, df

# df["column_temp"] = df["left"] // tolerance # nos devuelve el numero de columna para unas columnas de ancho teórico de "tolerance
# df = pd.merge(df, df.groupby(["column_temp"]).size().reset_index(name='counts'), on="column_temp") # contamos el numero de palabras cuyo inicio cae en el corte de column
# # cuantas mas haya, se entiende que más probable es que sea un corte de columna

first_selection, df_no_asignadas = buscar_similares(df[name_cols_temp], "right")
# second_selection, df_no_asignadas = buscar_similares(df_no_asignadas[name_cols_temp], "right") # mismo proceso pero buscando tabuladas a la derecha. Mantener el mismo threshold en ambas funciones.
second_selection, df_no_asignadas = buscar_similares(df_no_asignadas[name_cols_temp], "right", tolerance= tolerance*2, threshold=0.3)

def custom_concat(df1, df2):
    """
    Hacemos un custom concat para concatenar dataframes evitando que se repitan columnas
    :param df1:
    :param df2:
    :return:
    """
    max_col_df = df1.column_temp.max()
    df2.column_temp = df2.column_temp + max_col_df
    concated_df = pd.concat([df1, df2], axis=0)
    return concated_df


df = custom_concat(first_selection, second_selection)

gb = df.groupby(["column_temp"])
df = (
    gb.agg({'left': 'min'}).rename(columns={'left': 'min_left'})
    .join(gb.agg({'right': 'max'}).rename(columns={'right': 'max_right'}))
    .reset_index()
)
df = df.sort_values('min_left')
df['columna'] = df[['column_temp']].diff().any(axis=1).cumsum()+1
del df['column_temp']

# df1.to_excel(r'C:\Users\cvalientec\Documents\oesia\20201118_kpmg_cartas\080.01.kpmg.cee_ocr\excels\test3.xlsx')

from PIL import Image
import cv2
filename = r'/transformed_pngs/CCELETTER0254513_BBVA/CCELETTER0254513_BBVA_pag04/001-table.png'
img = cv2.imread(filename)

y1 = 0
y2 = img.shape[0]
for index, x in df["min_left"].items():
    cv2.line(img, (x, y1), (x, y2), (0, 0, 255), 4)
for index, x in df["max_right"].items():
    cv2.line(img, (x, y1), (x, y2), (255,0, 0), 4)

Image.fromarray(img).show()

margin = 100
df.min_left = df.min_left - margin

# add zeros in first row
df.loc[-1] = [0, 0, 0]  # adding a row
df = df.sort_values('min_left')
df["columna"] = df["columna"] +1

tabla = pd.DataFrame()
for cut in df.iterrows():
    for index, row in df1.iterrows():
        if (row['left'] >= cut["min_left"]) and (row['left'] < cut["max_right"]):
            tabla.iloc[row["fila"], cut["columna"]] = row.text

# y1 = 0
# y2 = img.shape[0]
# lista = [54, 659, 1217, 1675, 2540, 2757, 3160, 4049, 4376]
#
# for x in lista:
#     cv2.line(img, (x, y1), (x, y2), (0, 0, 255), 4)
#
# Image.fromarray(img).show()





