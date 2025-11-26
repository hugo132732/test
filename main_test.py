import pathlib
import regex as re
import os
import sys, traceback
import time
import socket
import json
import matplotlib.pyplot as plt
import xml.etree.cElementTree as ET
from datetime import timedelta
import subprocess
import datetime
import logging

def fill_table_configs():
    with open('Utils/currencies.json', 'r', encoding='utf-8') as fp:
        currencies = json.load(fp)['currencies']
    with open('Utils/digitalized_tables_info_template.json', 'r', encoding='utf-8') as fp:
        dig_tables_info = json.load(fp)
    with open('Utils/scanned_tables_info_template.json', 'r', encoding='utf-8') as fp:
        scan_tables_info = json.load(fp)

    currencies_regex = '|'.join(' ?'.join(curr.lower()) for curr in currencies)

    for bank_name in dig_tables_info:
        for table_id in dig_tables_info[bank_name]:
            for col_name in dig_tables_info[bank_name][table_id]['col_name_to_info']:
                regex = dig_tables_info[bank_name][table_id]['col_name_to_info'][col_name]['regex']
                try:
                    formatted_regex = regex.format(to_be_replaced_by_currencies_regex=currencies_regex)
                    dig_tables_info[bank_name][table_id]['col_name_to_info'][col_name]['regex'] = formatted_regex
                except:
                    pass

    for bank_name in scan_tables_info:
        for table_id in scan_tables_info[bank_name]:
            for col_name in scan_tables_info[bank_name][table_id]['col_name_to_info']:
                regex = scan_tables_info[bank_name][table_id]['col_name_to_info'][col_name]['regex']
                try:
                    formatted_regex = regex.format(to_be_replaced_by_currencies_regex=currencies_regex)
                    scan_tables_info[bank_name][table_id]['col_name_to_info'][col_name]['regex'] = formatted_regex
                except:
                    pass

    with open('Utils/digitalized_tables_info.json', 'w', encoding='utf-8') as fp:
        json.dump(dig_tables_info,fp, ensure_ascii=False, indent='\t')
    with open('Utils/scanned_tables_info.json', 'w', encoding='utf-8') as fp:
        json.dump(scan_tables_info, fp, ensure_ascii=False, indent='\t')


def read_config_bancos(path=r'./Utils/Configuracion.xml'):
    try:
        tree = ET.parse(path)
        logging.info(f"Return correct TREE: \n{tree}")  
    except FileNotFoundError as ex:
        logger.exception("No se ha encontrado fichero de configuración")
        raise ex
    root = tree.getroot()
    return root


def show_images(transfomed_imgs):
    for img in transfomed_imgs:
        plt.figure()
        plt.imshow(img)
        plt.show()


def get_config():

    usar_uipath = eval(root.find('usar_uipath').text)
    verbose = eval(root.find('verbose').text)
    logging.info("FIRST CONFIG VALUES")

    # subir cola de prueba BBVA
    # if usar_uipath:
    #     logger.info("Se están usando las colas de uipath")
    #     if desarrollando:
    #         logger.info("Se ha creado un elemento en la cola hardcodeado")
    #         upload_to_uipath(
    #             queue_name=cloud_orchestrator_config['queue_names']['conexion_bajada'],
    #             # la subo a la cola de bajada, porque es para probar a descargar una
    #             config_job=cloud_orchestrator_config['connection'],
    #             nif="pruebaBBVA",
    report={"CCLETTER": "CCELETTER0708818_SABADELL", "CCREQ": "CCREQ0049753", "Banco": "SABADELL", "Cliente": "Oesia",
                        "Ciudad Sucursal": "Madrid", "Fecha Recepcion": "11/26/2020", "Fecha Envio 1": "11/26/2020",
                        "Fecha Envio 2": "11/26/2020", "PDF": "Si",
                        "Path_PDF": "./in/PDF/CCELETTER0708818_SABADELL.pdf",
                        "Path_TXT": "./in/TXT/CCELETTER0708818_SABADELL.txt"}

    #     # try:
    #     #     report = download(
    #     #         queue_name=cloud_orchestrator_config['queue_names']['conexion_bajada'],
    #     #         config_job=cloud_orchestrator_config['connection']
    #     #     )
    #     #     if report is None:
    #     #         raise Exception('Bad request: status code != 200')
    #     # except NoItemEnColaException as e:
    #     #     logger.info("No hay item en la cola")
    #     #     raise NoItemEnColaException

    #     # logger.info("Se va a procesar el documento {}".format(os.path.split(report['Path_PDF'])[-1]))
    pdf_path = report['Path_PDF']
    bancos = [item.get('nombre') for item in root.iter("banco")]
    banco = [x for x in bancos if re.search(x, report["Banco"].lower())][0]
    output_file = report["Path_TXT"]

    # if not usar_uipath:
    #     logger.info("Se va a procesar un pdf determinado en el config")
    #     pdf_path = root.find('ruta').text
    file_name = os.path.split(pdf_path)[-1][0:-4]
    # logger.info("Se va a procesar el documento {}".format(file_name))

    if not usar_uipath:
        bancos = [item.get('nombre') for item in root.iter("banco")]
        try:
            banco = [x for x in bancos if re.search(x, file_name.lower())][0]  # inferimos el nombre del banco a partir del file_name
        except IndexError as ex:
            logger.error("No se ha podido identificar un banco concreto a partir del nombre del fichero")
            raise (ex)
        output_file = root.find('ruta_salida').text + file_name + ".txt"
        report = {}

    transformaciones = [item.get('nombre') for item in
                        root.findall(".bancos/banco/[@nombre='%s']/transformacion" % banco)]
    transformaciones.insert(0, 'original')
    transformaciones.insert(1, 'get_grayscale')
    parametros = [item.get('param') for item in root.findall(".bancos/banco/[@nombre='%s']/transformacion" % banco)]
    parametros.insert(0, None)
    parametros.insert(0, None)

    return report, usar_uipath,  output_file, pdf_path, transformaciones, parametros, banco, verbose


def get_parametros(root, banco):
    dp["anchura_tablas"] = [float(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/anchura_tablas" % banco)][0]
    dp["altura_tablas"] = [float(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/altura_tablas" % banco)][0]
    dp["get_contours_SUBTRACT_FROM_MEAN"] = [int(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/get_contours_SUBTRACT_FROM_MEAN" % banco)][0]
    dp["alargar_verticales_hasta"] = [int(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/alargar_verticales_hasta_en_deteccion_tablas" % banco)][0]
    dp["tesseract_config"] = [item.text for item in root.findall(".bancos/banco/[@nombre='%s']/tesseract_config" % banco)][0]
    try:
        dp["ocr_cells_SUBTRACT_FROM_MEAN"] = [int(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/ocr_cells_SUBTRACT_FROM_MEAN" % banco)][0]
    except IndexError as ex:
        dp["ocr_cells_SUBTRACT_FROM_MEAN"] = 0
    try:
        dp["altura_tablas_deteccion_celdas"] = [float(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/altura_tablas_deteccion_celdas" % banco)][0]
    except IndexError as ex:
        dp["altura_tablas_deteccion_celdas"] = 0.4
    try:
        dp["anchura_tablas_deteccion_celdas"] = [float(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/anchura_tablas_deteccion_celdas" % banco)][0]
    except IndexError as ex:
        dp["anchura_tablas_deteccion_celdas"] = 0.9
    try:
        dp["alargar_verticales_hasta_en_deteccion_celdas"] = [float(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/alargar_verticales_hasta_en_deteccion_celdas" % banco)][0]
    except IndexError as ex:
        dp["alargar_verticales_hasta_en_deteccion_celdas"] = 3000
    try:
        dp["dpi"] = [int(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/dpi" % banco)][0]
    except IndexError as ex:
        dp["dpi"] = 500
    try:
        dp["borrar_cuadricula"] = eval([item.text for item in root.findall(".bancos/banco/[@nombre='%s']/borrar_cuadricula" % banco)][0])
    except IndexError as ex:
        dp["borrar_cuadricula"] = False
    try:
        dp["NO_buscar_tablas"] = eval([item.text for item in root.findall(".bancos/banco/[@nombre='%s']/NO_buscar_tablas" % banco)][0])
    except IndexError as ex:
        dp["NO_buscar_tablas"] = False
    try:
        dp["stopper_word"] = [item.text for item in root.findall(".bancos/banco/[@nombre='%s']/stopper_word" % banco)][0]
    except IndexError as ex:
        dp["stopper_word"] = ""
    try:
        dp["filas_por_encima_cabeceras"] = [int(item.text) for item in root.findall(".bancos/banco/[@nombre='%s']/filas_por_encima_cabeceras" % banco)][0]
    except IndexError as ex:
        dp["filas_por_encima_cabeceras"] = 0
    try:
        dp["addBorder"] = eval([item.text for item in root.findall(".bancos/banco/[@nombre='%s']/addBorder" % banco)][0])
    except IndexError as ex:
        dp["addBorder"] = True
    dp["guardar_secuencia_imgs"] = eval(root.find('guardar_secuencia_imgs').text)
    dp["pintar_lineas"] = eval(root.find('pintar_lineas').text)
    dp["guardar_excel"] = eval(root.find('guardar_excel').text)
    try:
        dp["recortar_celdas_a_partir_de_cuadriculas"] = eval([item.text for item in root.findall(".bancos/banco/[@nombre='%s']/recortar_celdas_a_partir_de_cuadriculas" % banco)][0])
    except IndexError as ex:
        dp["recortar_celdas_a_partir_de_cuadriculas"] = False

    return dp


def make_file(path: str):
    path = pathlib.Path(path)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w') as fp:
        pass


def remove_file(path: str):
    path = pathlib.Path(path)
    path.unlink(missing_ok=True)


if __name__ == '__main__':

    fill_table_configs()
    logging.info("^*************************** LOADING CONGIFS")

    # from cloud_orchestrator.cloud_orchestrator import download, upload_to_uipath
    # from cloud_orchestrator.cloud_orchestrator.invokeOrquestrator import start_job
    # from cloud_orchestrator.config_reader import cloud_orchestrator_config
    # from cloud_orchestrator.cloud_orchestrator.invokeOrquestrator import NoItemEnColaException
    from img import funciones_aux as aux
    #import logging.config
    #from Utils.setup_logging import setup_logging
    # from mongo_wrapper import MongoWrapper, mongo_wrapper
    # from elasticsearch_wrapper import ElasticSearchWrapper
    import parsers
    import pdfplumber
    import ocr
    from digitalized_pdfs import PdfParser
    from table_structure_drawer import BbvaTableSearcher

    with open('Utils/control.json', 'r', encoding='utf-8') as fp:
        control_config = json.load(fp)

    logging.info("************************************* Past Configuration")
    os.makedirs("log", exist_ok=True)
    #setup_logging("Utils/logging.yaml")
    logger = logging.getLogger(__name__)
    desarrollando = False
    contador_ejecuciones = 1
    root = read_config_bancos()
    # bank_to_table_searcher = {
    #     'bbva': BbvaTableSearcher()
    # }

    proccessed_items_before_run_step2 = 0
    #while True:
    if desarrollando == False:
        #ini = time.perf_counter()
        #fecha_inicio = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        error = None
        NoItemEnCola = None
        try:
            # try:
            report, usar_uipath,  output_file, pdf_path, transformaciones, parametros, banco, verbose = get_config()
            #     NoItemEnCola = False
            #     proccessed_items_before_run_step2 += 1
            #     make_file(control_config['processing_file_flag_file_path'])
            # except NoItemEnColaException as e:
            #     NoItemEnCola = True
            #     logger.info("No hay item en la cola")
            #     if proccessed_items_before_run_step2 > 0:
            #         result = start_job(
            #             cloud_orchestrator_config['connection'],
            #             cloud_orchestrator_config['jobs']['step2']['package_name'],
            #             cloud_orchestrator_config['jobs']['step2']['robot_name']
            #         )
            #         if result:
            #             logger.info('Job "Step2" iniciado')
            #             proccessed_items_before_run_step2 = 0
            #         else:
            #             logger.warning('Job "Step2" no se ha podido iniciar')
            #         remove_file(control_config['processing_file_flag_file_path'])
            #     time.sleep(600)
            #     continue
            # except Exception as e:
            #     NoItemEnCola = False
            #     logger.warning(f'Error en la peticion al orquestador: {e}', exc_info=True)
            #     remove_file(control_config['processing_file_flag_file_path'])
            #     time.sleep(60)
            #     continue


            dp = {} # diccionario parametros

            # try:
            dp = get_parametros(root, banco)  # dp = diccionario parametros

            logger.info('############################ Nuevo elemento a procesar ############################')
            pdf_name = os.path.split(pdf_path)[-1]
            CCLETTER_number = re.sub(r"\D+","",pdf_name)

            # decidir typed_pdf or ocr
            pdf = pdfplumber.open(pdf_path)
            tipo_proceso = aux.decidir_tipo_pdf(pdf, banco)
            logging.info(f"************************************* PaTH PROCESSING {pdf_path}")
            logging.info("Procesando pdf {}".format(pdf_name))

            if tipo_proceso == "ocr":
                formatted_text, df_conf, confianza = ocr.ocr.parse_ocr(pdf_path,
                                                                        banco,
                                                                        dp,
                                                                        transformaciones,
                                                                        parametros,
                                                                        verbose,
                                                                        root,
                                                                        report,
                                                                        bank_to_table_searcher)
                logger.info(f'************************************ \n {formatted_text} \n {confianza}')
                report['confianza'] = confianza
            elif tipo_proceso == "typed_pdf":
                _, formatted_text = PdfParser.parse(pdf_path, banco) # devuelve tupla con ruta y el texto (formatted_text)
                report['confianza'] = 'digital'

            # if banco == "bbva":  # TODO: fix and activate
            #     formatted_text = parsers.bbva.ObservationsFieldParser.parse(formatted_text)
            #     # formatted_text = parsers.bbva.AuthSignParser.parse(formatted_text)

            formatted_text = re.sub('[\'"]', '', formatted_text)
            logger.info('############################ TXT ############################ \n{}'.format(formatted_text))
            with open(output_file, 'w', encoding="utf-8") as f:
                f.write(formatted_text)
            logger.info("{} exportado correctamente".format(output_file))
            # if usar_uipath:
            #     upload_to_uipath(
            #         queue_name=cloud_orchestrator_config['queue_names']['conexion_subida'],
            #         config_job=cloud_orchestrator_config['connection'],
            #         nif=pdf_name,
            #         report=report
            #     )
        except Exception as ex:
            error = str(ex).replace("'","").replace('"','')
            logger.exception(f"\n{error}")
        #     if "report" not in locals():
        #         logger.info("No se pudo leer el item a procesar")
        #     elif usar_uipath:
        #         report["Descripción del error"] = str(error) # aqui habra que poner el traceback, pero lo haremos cuando estemos de nuevo trabajando con colas
        #         if "numero de intentos ocr" in report:
        #             report["numero de intentos ocr"] += 1
        #         else:
        #             report["numero de intentos ocr"] = 1

        #         while True:
        #             try:
        #                 if report["numero de intentos ocr"] > 0:
        #                     upload_to_uipath(
        #                         queue_name=cloud_orchestrator_config['queue_names']['conexion_fallo_NO_REINTENTAR'],
        #                         config_job=cloud_orchestrator_config['connection'],
        #                         nif=pdf_name,
        #                         report=report
        #                     )
        #                 else:
        #                     upload_to_uipath(
        #                         queue_name=cloud_orchestrator_config['queue_names']['conexion_bajada'],
        #                         config_job=cloud_orchestrator_config['connection'],
        #                         nif=pdf_name,
        #                         report=report
        #                     )
        #                 break
        #             except Exception as e:
        #                 logger.warning(f'Fallo en la subida de items al orquestador {e}\nreport={report}', exc_info=True)
        #                 time.sleep(60)
        # finally:
        #     if ("banco" in locals() or error is not None) and NoItemEnCola == False:
        #         contador_ejecuciones += 1
        #         try:
        #             trace_date = datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        #             logging.info(f"************************************* ELASTIC SEARCHING:  {trace_date}")
        #             elasticsearch_wrapper = ElasticSearchWrapper()
        #             elasticsearch_wrapper.insert_extracted_data(
        #                 start_datetime=fecha_inicio,  # para saber cuanto ha tardado
        #                 end_datetime=trace_date,
        #                 bank_name=banco if "banco" in locals() else None,
        #                 pdf_name=pdf_name if "pdf_name" in locals() else None,
        #                 CCLETTER=CCLETTER_number if "CCLETTER_number" in locals() else None,
        #                 extracted_data=formatted_text if "formatted_text" in locals() else None,
        #                 error=error if "error" in locals() else None,
        #                 confianza=confianza if "confianza" in locals() else None,
        #                 maquina=str(socket.getfqdn()),
        #                 project_name="080.01.kpmg.cee_ocr")
        #         except Exception as ex:
        #             logger.exception("No se ha podido guardar en elastic {}\n{}".format(pdf_name if "pdf_name" in locals() else None, ex))

        #         try:
        #             mongo_wrapper = MongoWrapper()
        #             logging.info(f"************************************* MONGO:  {mongo_wrapper}")
        #             mongo_wrapper.insert_extracted_data(bank_name=banco if "banco" in locals() else None,
        #                                                 pdf_name=pdf_name if "pdf_name" in locals() else None,
        #                                                 last_commit_hash=subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode("utf-8"),
        #                                                 extracted_data=formatted_text if "formatted_text" in locals() else None,
        #                                                 error=error if "error" in locals() else None,
        #                                                 execution_date=trace_date,
        #                                                 CCLETTER=CCLETTER_number if "CCLETTER_number" in locals() else None,
        #                                                 confianza=confianza if "confianza" in locals() else None
        #                                                 )
        #             mongo_wrapper = MongoWrapper(collection="estadisticas")
        #             mongo_wrapper.insert_estadisticas(bank_name=banco if "banco" in locals() else None,
        #                                               pdf_name=pdf_name if "pdf_name" in locals() else None,
        #                                               execution_date=trace_date,
        #                                               tesseract_dict=df_conf.to_dict('records') if "df_conf" in locals() else None
        #                                               )
        #         except Exception as ex:
        #             logger.exception("No se ha podido guardar en mongo {}\n{}".format(pdf_name if "pdf_name" in locals() else None, ex))

        #     if NoItemEnCola is not True:
        #         duration = timedelta(seconds=time.perf_counter() - ini)
        #         logger.info('El documentó tardó: {}'.format(duration))
        #     if "root" in locals():
        #         intervalo = int(root.find('intervalo_entre_ejecuciones').text)
        #         borrar_cada = int(root.find('borrar_cada').text)
        #         logger.info("Ejecución terminada, esperando {} segundos para pasar a la siguiente".format(intervalo))
        #         time.sleep(intervalo)
        #         if contador_ejecuciones % borrar_cada == 0:
        #             logger.info("Borrando archivos generados por los procesos")
        #             aux.borrar_elementos_creados()
            # else:
            #     time.sleep(10)