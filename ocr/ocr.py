import regex as re
import os
import cv2
import pandas as pd
from pdf import Pdf
from img import ImgConverter, img_transformer
import ocr_tables
from detect_barcode import detect_barcode, detect_vertical_barcode
from img import funciones_aux as aux
import logging
import producto
import parsers
from deskew import deskew
import io, csv
from table_text_transformer import TableTextTransformer
import numpy as np
from table_structure_drawer import TableFixer
from search_tb_coords_v3_con_ordenacion import fromTbImageToDF
import structurer
import json
import pytesseract
from table_parser import ScanTableParser, ScanZigzagTableParser, ScanBschAvalesTableParser, ScanTableParseByCoords, ScanAbancaDepValEmpTableParser, ScanAbancaMultifinanciacionTableParser
from typing import List, Tuple
from PIL import Image
from .post_processor import PostProcessor


with open('Utils/scanned_tables_info.json', 'r', encoding='utf-8') as fp:
    tables_info = json.load(fp)


custom_table_parsers = {
    'abanca': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['abanca']},
        'depositos_de_valores_y_emprestitos': [ScanAbancaDepValEmpTableParser.parse],
        'confirming': [ScanZigzagTableParser.parse],
        'prestamos': [ScanTableParser.parse, ScanZigzagTableParser.parse],
        'multifinanciacion': [ScanAbancaMultifinanciacionTableParser.parse]
    },
    'bankia': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['bankia']}
    },
    'bankinter': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['bankinter']}
    },
    'bbva': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['bbva']}
    },
    'santander|bsch': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['santander|bsch']},
        'avales': [ScanBschAvalesTableParser.parse]
    },
    'sabadell': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['sabadell']},
        'garantias_prestadas': [ScanTableParseByCoords.parse]
    },
    'la_caixa|caixabank': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['la_caixa|caixabank']}
    },
    'ibercaja': {
        **{table_id: [ScanTableParser.parse] for table_id in tables_info['ibercaja']}
    }
}


def select_currency_candidate(curr_candidates):
    for candidate in curr_candidates:
        if (type(candidate) is str) and candidate:
            return candidate


def remove_extra_currency_cols(table):
    currency_cols = [col_name for col_name in table.columns if re.fullmatch('divisa(_#[0-9]+)?', col_name, re.IGNORECASE)]
    logging.info("")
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


def apply_correct_parser(
        table_parsers: List[classmethod], df: pd.DataFrame, page_width: float, table_info: dict
) -> Tuple[pd.DataFrame, str, str]:
    tb_df, prev_text, post_text = None, None, None
    for table_parser in table_parsers:
        tb_df, prev_text, post_text = table_parser(df, page_width, table_info)
        if not tb_df.empty:
            break
    return tb_df, prev_text, post_text


def parse_ocr(pdf_path: str,
              banco: str,
              dp:dict,
              transformaciones:list,
              parametros: list,
              verbose:bool,
              root,
              report:dict,
              bank_to_table_searcher:dict):

    logger = logging.getLogger(__name__)

    pdf_name = os.path.split(pdf_path)[-1]

    imgs = Pdf.pdf_to_imgs(pdf_path, verbose=True, dpi=dp["dpi"])

    # comprobacion de si tiene lineas de escaner

    logger.info("Aplicando transformaciones: {}".format(",".join(transformaciones)))
    habilitar_enderezar = eval(root.find('habilitar_enderezar').text)
    transformed_imgs, paths = img_transformer.transform_imgs(imgs, guardar_transformaciones=dp["guardar_secuencia_imgs"],
                                                             transformaciones=transformaciones,
                                                             parametros=parametros, banco=banco,
                                                             parametros_tablas=dp,
                                                             path=pdf_path,
                                                             habilitar_enderezar=habilitar_enderezar)

    num_seq_transformacion = len(transformaciones)+2
    extraer_codigo_barras = eval(root.find('extraer_codigo_barras').text)
    if extraer_codigo_barras:
        logger.info("Se va a detectar y extraer código de barras")
        CCELETTERXXX_imgs, transformed_imgs = map(list, zip(*
                                                            [detect_barcode(img, verbose=verbose) for idx, img in enumerate(transformed_imgs)]  # cada vez que se llama a la funcion devuelve lo que hay por debajo del codigo de barras, y la imagen completa con el codigo de barras borrado
                                                            ))
        CCELETTERXXX_imgs = [i for i in CCELETTERXXX_imgs if i is not None]

        if len(CCELETTERXXX_imgs) == 0:  # si no ha encontrado codigos de barra en horizontal, los busca en vertical
            CCELETTERXXX_imgs, transformed_imgs = map(list, zip(*
                                                                [detect_vertical_barcode(img, verbose=verbose) for idx, img in enumerate(transformed_imgs)]  # cada vez que se llama a la funcion devuelve lo que hay por debajo del codigo de barras, y la imagen completa con el codigo de barras borrado
                                                                ))
            CCELETTERXXX_imgs = [i for i in CCELETTERXXX_imgs if i is not None]  # borrar elementos None, que es lo que devuelve si no encontró ningun codigo de barras
        if dp["guardar_secuencia_imgs"]:
            paths = aux.guardar_transformacion_en_disco(transformed_imgs, pdf_path,  str(num_seq_transformacion) + "_borrar_barcode")
            num_seq_transformacion += 1

    if habilitar_enderezar:
        # logger.info("Se va a enderezar la imagen")
        transformed_imgs, debug_imgs = map(list, zip(*
                                                     [deskew(img, verbose=verbose, numPag=idx + 1) for idx, img in enumerate(transformed_imgs)]
                                                     ))
        if dp["guardar_secuencia_imgs"]:
            paths = aux.guardar_transformacion_en_disco(debug_imgs, pdf_path, str(num_seq_transformacion) + "_enderezar")
            num_seq_transformacion += 1

    # if dp["NO_buscar_tablas"]: # esta funcion puede crear dos png a partir del primero asi que hay que tener cuidado de borrar el primero y guardar dos en disco
    #     transformed_imgs, paths = aux.segmentar_por_linea_horizontal(transformed_imgs, paths, verbose=verbose)

    if dp["borrar_cuadricula"]:
        transformed_imgs = [ocr_tables.borrar_cuadricula(input_img=img, anchura_tablas=dp["anchura_tablas"], altura_tablas=dp["altura_tablas"], gc_sfm=dp["get_contours_SUBTRACT_FROM_MEAN"], alargar_verticales_hasta=dp["alargar_verticales_hasta"], verbose=False) for idx, img in enumerate(transformed_imgs)]
        logger.info("Se borra cuadrículas")
        if dp["guardar_secuencia_imgs"]:
            paths = aux.guardar_transformacion_en_disco(transformed_imgs, pdf_path, str(num_seq_transformacion) + "_borrar_cuadriculas")
            num_seq_transformacion += 1



    if dp["pintar_lineas"]:
        img_and_df_pairs = [
            (
                img,
                pd.DataFrame(ImgConverter.img_to_dict(img,
                                                      banco,
                                                      tesseract_config=dp["tesseract_config"]))
            ) for img in transformed_imgs
        ]

        [aux.guardar_en_excel(path, df[1]) for path, df in zip(paths, img_and_df_pairs)]
        logger.info("Se pinta líneas")
        margins = (-10, -10, 10, 10)
        transformed_imgs = TableFixer.fix_tables(img_and_df_pairs, bank_to_table_searcher[banco.lower()], margins, verbose=verbose)
        paths = aux.guardar_transformacion_en_disco(transformed_imgs, pdf_path, str(num_seq_transformacion) + "_pintar_lineas")

    paths = aux.guardar_transformacion_en_disco(transformed_imgs, pdf_path)

    if dp["guardar_excel"]:
        img_and_df_pairs = [
            (
                img,
                pd.DataFrame(ImgConverter.img_to_dict(img,
                                                      banco,
                                                      tesseract_config=dp["tesseract_config"]))
            ) for img in transformed_imgs
        ]

        [aux.guardar_en_excel(path, df[1]) for path, df in zip(paths, img_and_df_pairs)]

    # TODO: comment this block to not process tables
    if not dp["NO_buscar_tablas"]:  # si no pones nada en el banco de turno en el config entonces buscará tablas
        logger.info("Detección y extracción de tablas")
        paths, _ = ocr_tables.extract_tables(paths, banco, transformed_imgs, dp["anchura_tablas"], dp["altura_tablas"], gc_sfm=dp["get_contours_SUBTRACT_FROM_MEAN"], avh=dp["alargar_verticales_hasta"], verbose=verbose)
    elif dp["NO_buscar_tablas"]: # NO_buscar_tablas es buscarlas mediante palabras clave
        # if banco == "santander|bsch":
        par = parsers.bsch.Searcher(transformed_imgs=transformed_imgs, banco=banco, paths=paths, verbose=True)
        paths, _ = par.search_tables()

    umbral_conf = umbral = root.find(".bancos/banco/[@nombre='%s']/umbral_conf" % banco).get('param')
    text = ''
    text_by_coords = ''
    df_conf = pd.DataFrame()
    lista_estadisticas_por_tabla = []
    for ix, item in enumerate(paths):
        if dp["stopper_word"] != "" and dp["stopper_word"] in text:
            break
        if "table" in item:
            logger.debug("Detección y extracción de celdas {}".format(item))
            table_path = item
            if not os.path.exists(table_path):
                continue

            estadisticas_tabla = pd.DataFrame(ImgConverter.img_to_dict(Image.open(table_path),
                                                  banco,
                                                  tesseract_config="--psm 4"))
            nom_excel = "_".join(table_path.split("\\")[-2:])[:-4]
            aux.guardar_tb_stats_en_excel(nom_excel, estadisticas_tabla)
            # lista_estadisticas_por_tabla = lista_estadisticas_por_tabla.append()

            if dp["recortar_celdas_a_partir_de_cuadriculas"]:
                filenames = []
                cells_paths = ocr_tables.extract_cells(table_path, banco,
                                                       anchura_tablas=dp["anchura_tablas_deteccion_celdas"],
                                                       altura_tablas=dp["altura_tablas_deteccion_celdas"],
                                                       gc_sfm=dp["get_contours_SUBTRACT_FROM_MEAN"],
                                                       alargar_vert_hasta_detecc_celdas=dp["alargar_verticales_hasta_en_deteccion_celdas"],
                                                       dp=dp,
                                                       verbose=verbose,
                                                       addBorder=dp["addBorder"])
                for cell in cells_paths:
                    filename, df_conf = ocr_tables.ocr_cells(cell, ['--psm 4 -c preserve_interword_spaces=1'], ocr_cells_SUBTRACT_FROM_MEAN=dp["ocr_cells_SUBTRACT_FROM_MEAN"], banco=banco, data_for_Train=True, df_conf=df_conf)
                    filenames.append(filename)
                df_conf['page_num'] = ix + 1
                csv_string = ocr_tables.text_files_to_csv(filenames, banco)
                csv_string = re.sub("\r\n", '\n', csv_string)
                prev_text, post_text = '', ''
            else:
                #################
                img = cv2.imread(table_path, 0)
                img, _ = deskew(img, verbose=False)
                _, img = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                df_orig = pd.DataFrame(pytesseract.image_to_data(
                    img, lang="spa+eng", config="--psm 4", output_type=pytesseract.Output.DICT
                ))
                table_id = table_path.split('#')[-3].lower()
                section_id = table_path.split('#')[-2].lower()
                table_parsers = custom_table_parsers[banco][table_id]
                tb_df, prev_text, post_text = apply_correct_parser(table_parsers, df_orig, img.shape[1], tables_info[banco][table_id])  # table_parser(df_orig, tables_info[banco][table_id])
                tb_df = remove_extra_currency_cols(tb_df)
                #######################
                # tb_df, prev_text, post_text = fromTbImageToDF(table_path, metodo="left", multiplier=1.7, verbose=True, df_orig=estadisticas_tabla, banco=banco)
                table_id = table_path.split('#')[-3].lower()
                # struc_instance = None
                # try:
                #     struc_instance = structurer.Structurer(tb_df, banco, verbose, table_name=table_id)
                #
                #     if struc_instance.config_struct:
                #         fixer_instance = structurer.Fixer(tb_df, banco, verbose, table_name=struc_instance.table_id)
                #         if 'fixer_instance.fixers' in locals():
                #             for method in fixer_instance.fixers:
                #                 if hasattr(fixer_instance, method):
                #                     method_to_call = getattr(fixer_instance, method)
                #                     tb_df = method_to_call()
                #                 else:
                #                     logger.info("No hay un metodo '{}' definido en tb_fixer.py".format(method),
                #                                 exc_info=True)
                # except AttributeError:
                #     logger.info("No se ha encontrado la tabla {} en config_tb_structure.json".format(table_id))

                table_name = tables_info[banco][table_id]['table_name']
                if section_id.lower() != "none":
                    table_name += f'_{section_id}'
                # table_headers = tables_info.get(banco.lower(), {}) \
                #                     .get(table_id, {}) \
                #                     .get('col_name_to_info', {}).keys() or [
                #                     f'table with id {table_id} in bank {banco} not found']
                table_headers = tb_df.columns
                headers_csv_like = ';'.join(table_headers)
                csv_string = f'[{table_name}]\n[{headers_csv_like}]\n' \
                             + tb_df.to_csv(sep=';', index=False, header=False, line_terminator='\n') \
                             + f'[fin tabla {table_name}]\n'

                # csv_string = tb_df.to_csv(sep=";", index=False, header=False, line_terminator='\n')

            # correcciones genéricas a las tablas
            tra = TableTextTransformer(banco=banco)
            csv_string02 = tra.sustituir_en_cada_fila(csv_string)

            # correcciones específicas por tipo de columna
            # if False and len(csv_string02.splitlines()) > 1:
            #     try:
            #         if dp["filas_por_encima_cabeceras"] > 0:
            #             titulo, cab_y_datos = csv_string02.split('\n', dp["filas_por_encima_cabeceras"])
            #             text = f'{text}\n{titulo}'
            #         else:
            #             cab_y_datos = csv_string02
            #         pro = producto.Producto(csv_string=cab_y_datos)
            #         df = pro.df
            #         cabeceras = df.columns.values
            #         tipos = pro.obtenerTipos(cabeceras)
            #         with pd.option_context('display.max_rows', None, 'display.max_columns', None):
            #             logger.info("Se va a validar la siguiente tabla\n {}\n con estos tipos detectados\n{}".format(df.to_string() ,tipos))
            #
            #
            #         for index, (col, func) in enumerate(zip(df.columns, tipos)):
            #             try:
            #                 method_to_call = getattr(pro, func)
            #                 df.iloc[:, index] = df.iloc[:, index].apply(method_to_call)
            #             except AttributeError as ex:
            #                 nom_tabla = item.split("\\")[-2:]
            #                 nom_tabla = "_".join(nom_tabla)
            #                 logger.debug("No hay una función de validación para la tabla {} columna '{}'".format(nom_tabla, col))
            #             except TypeError as typerr:  # esta excepcion se produce cuando intentas validar una columna de tipo numerico y se encuentra un nan
            #                 continue
            #         df = df.replace(r'^\s*$', "BS", regex=True)
            #         with pd.option_context('display.max_rows', None, 'display.max_columns', None):
            #             logger.info("Aspecto final del dataframe tras las validaciones\n {}".format(df.to_string()))
            #         csv_string04 = df.to_csv(index=False, sep=";", na_rep="BS")  # , float_format=pro.d["parametros"][nom_producto]["float_format"])
            #         # logger.info("Se ha podido validar por columnas con la tabla {}".format(item))
            #
            #         # csv_string03 = csv_string02
            #     except Exception as ex:
            #         logger.info("No ha sido posible validar por columnas con la tabla {}".format(item), exc_info=True)
            #         print(ex)
            #         csv_string04 = csv_string02
            # else:
            #     csv_string04 = csv_string02
            #     logger.info("tabla {} no tiene filas así que no se valida por columnas".format(item))
            #
            # text = f'{text}\n{csv_string04}'
            bl = '\n'

            # if not struc_instance:
            #     f"No se ha encontrado la tabla {table_id} en config_tb_structure.json"
            #     text = f'{text}\n#No se ha encontrado la tabla {table_id} en config_tb_structure.json#\n{(prev_text or "")}\n{csv_string02}\n{(post_text or "")}'
            # else:
            #     text = f'{text}\n{("#fallo cabeceras#" + bl) if not struc_instance.colNamesSucces else ""}{(prev_text or "")}\n{csv_string02}\n{(post_text or "")}'

            # with open(table_path, 'w') as f:
            #     f.write(csv_string04)

            text += f'{(prev_text or "")}\n{csv_string}\n{(post_text or "")}\n'
        else:
            png_path = item
            img = cv2.imread(png_path)
            data = ImgConverter.img_to_dict(img, banco, tesseract_config=dp["tesseract_config"])
            tess_df = pd.DataFrame(data)
            tess_df['page_num'] = ix + 1
            df_conf = df_conf.append(tess_df)
            text = f'{text}\n{aux.df_to_text_02(tess_df, umbral_conf, os.path.split(item)[-1][:-4], ix)}'
            # text_by_coords = f'{text_by_coords}\n{aux.df_to_text_03(tess_df, umbral_conf, pdf_name[:-4], ix)}'
    logger.info("Se ha aplicado tesseract con la siguiente conf: {}".format(dp["tesseract_config"]))

    if not df_conf.empty:
        confianza = round((df_conf[(df_conf['text'] != "")])['conf'].mean(), 1)
    else:
        confianza = 0
    report["confianza"] = confianza

    # text = re.sub(ImgConverter.vocals_re, lambda m: ImgConverter.vocals_transform[m.group()], text)  # .lower()
    formatted_text = re.sub('\r\n', '\n', text)

    if False: # este if corresponde a lo que se hace si nos llega el string de la pagina completa e intentamos tratar tablas a apartir del string
        if banco == "bbva":
            df_list = parsers.bbva.parse_table(formatted_text)  # si hay varias tablas: df y text_to_table tendran que ser listas me imagino
        elif banco == "santander|bsch":
            par = parsers.bsch.Parser(text=formatted_text, banco=banco)
            df_list = par.parse_table()  # csv_list es una lista de tuplas conteniendo un string que separa cada columna por ; y match_to_replace, que luego habra que reemplazarla en formatted_text
        # except AttributeError as ex:
        #     logger.info("No se ha podido encontrar tablas en la carta: {}\n{}".format(pdf_name, ex))

        for i in df_list:
            if isinstance(i[0], pd.DataFrame):
                match_to_replace = i[1]
                df = i[0]
                pro = producto.Producto(df=df)
                cabeceras = df.columns.values
                tipos = pro.obtenerTipos(cabeceras)

                for index, (col, func) in enumerate(zip(df.columns, tipos)):
                    try:
                        method_to_call = getattr(pro, func)
                        # df[col] = df[col].apply(method_to_call, args=(pro.reemplazos["columnas"].get(func),))
                        df.iloc[:, index] = df.iloc[:, index].apply(method_to_call)
                    except AttributeError as ex:
                        nom_tabla = item.split("\\")[-2:]
                        nom_tabla = "_".join(nom_tabla)
                        logger.debug("No hay una función de validación para la tabla {} columna '{}'".format(nom_tabla, col))
                    except TypeError as typerr:  # esta excepcion se produce cuando intentas validar una columna de tipo numerico y se encuentra un nan
                        continue
                df = df.replace(r'^\s*$', "BS", regex=True)
                csv_from_table = df.to_csv(index=False, sep=";", na_rep="BS")
                formatted_text = formatted_text.replace(match_to_replace, csv_from_table)

            elif isinstance(i[0], list):
                match_to_replace = i[1]
                csv_from_table = i[0]

                csv_file = io.StringIO()
                writer = csv.writer(csv_file, delimiter=';')
                writer.writerows(csv_from_table)

                csv_from_table = csv_file.getvalue()

                formatted_text = formatted_text.replace(match_to_replace, csv_from_table)

    if banco == "santander|bsch":
        match = re.search(r'(?<=Cuentas Corrientes y Depositos a plazo){e<=2}.*(?=interviniente)', string=formatted_text, flags=re.DOTALL)
        if match:
            match = match.group()
            modificado = re.sub(r"([A-Z])([ —]+)(\d{4})", r'\g<1>   \g<3>', match, flags=re.DOTALL | re.MULTILINE)
            formatted_text = formatted_text.replace(match, modificado, 1)
    if banco == "kutxa":
        match = re.search(r'(?<=Atentamente).*', string=formatted_text, flags=re.DOTALL)
        if match:
            match = match.group()
            modificado = re.sub(r"(\d{1}[,.]\d{2})( +)([A-Z]{1})", r'\g<1>   \g<3>', match, flags=re.DOTALL | re.MULTILINE)
            formatted_text = formatted_text.replace(match, modificado, 1)

    return PostProcessor.apply_all_transforms(formatted_text, banco), df_conf, confianza


def merge_identical_tables(text: str, bank_name: str) -> str:
    if bank_name not in tables_info:
        return text
    if bank_name == 'la_caixa|caixabank':
        return text

    table_name_to_col_names = {
        table_info['table_name']: list(table_info['col_name_to_info'].keys())
        for table_info in tables_info[bank_name].values()
    }
    for table_name, col_names in table_name_to_col_names.items():
        table_name_regex_like = re.escape(table_name)
        col_names_regex_like = re.escape(";".join(col_names))
        regex_exp = f'\[fin tabla {table_name_regex_like}\].*?\[{table_name}\]\n\[{col_names_regex_like}\]\n'
        text = re.sub(regex_exp, '', text, flags=re.DOTALL)
    return text


class Ocr:
    def __init__(self):
        pass



