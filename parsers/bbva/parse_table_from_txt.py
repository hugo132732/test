import regex as re
import pandas as pd
import logging



def parse_table(text):
    logger = logging.getLogger(__name__)
    df_list = []
    match = re.search(r'(Oficina principal){e<=2}(.+?)[\r\n]{2}(.+?)[\r\n]{2}', string=text, flags=re.DOTALL)
    try:
        table_string = match.group(1) + match.group(2) + match.group(3)
    except AttributeError as ex:
        logger.info("No se ha encontrado tabla en la carta")
        return df_list
    print(text)
    print("#"*30)
    print(table_string)

    lines = table_string.split("\n")

    new_list = [line.strip() for line in lines]
    new_list = [line for line in new_list if len(line)>=1]
    new_list2 = [re.split(r'\s{2,}(?=[A-Z])|\s{3,}', line) for  line in new_list]
    reverse_list = [line[::-1] for line in new_list2]
    headers = reverse_list.pop(0)
    try:
        df = pd.DataFrame(reverse_list, columns=headers, dtype=object)
    except ValueError as ex:
        logger.info("No se ha podido convertir a dataframe")
        return df_list
    df.fillna("", inplace=True)
    df = df.iloc[:, ::-1] # invertimos las columnas para que nos quede el dataframe normal
    df_list.append((df, match.group()))

    return df_list # devolvemos el string sobre el que se hizo match para asi poder sustituir despues cuando esten todas las transformaciones

# # correcciones específicas por tipo de columna
# if len(lines.splitlines()) > 1:
#     try:
#         if dp["filas_por_encima_cabeceras"] > 0:
#             titulo, cab_y_datos = csv_string02.split('\n', dp["filas_por_encima_cabeceras"])
#             text = f'{text}\n{titulo}'
#         else:
#             cab_y_datos = csv_string02
#         pro = producto.Producto(csv_string=cab_y_datos)
#         df = pd.read_csv(pro.csv_stringIO, sep=";", dtype=object)
#         cabeceras = df.columns.values
#         tipos = pro.obtenerTipos(cabeceras)
#
#         for col, func in zip(df.columns, tipos):
#             try:
#                 method_to_call = getattr(pro, func)
#                 df[col] = df[col].apply(method_to_call, args=(pro.reemplazos["columnas"].get(func),))
#             except AttributeError as ex:
#                 nom_tabla = item.split("\\")[-2:]
#                 nom_tabla = "_".join(nom_tabla)
#                 logger.debug("No hay una función de validación para la tabla {} columna '{}'".format(nom_tabla, col))
#         csv_string04 = df.to_csv(index=False, sep=";", na_rep="BS")