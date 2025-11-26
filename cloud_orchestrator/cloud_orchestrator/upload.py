import logging
from .invokeOrquestrator import invokeOrquestrator_up


def upload_to_uipath(queue_name, config_job, nif, report):
    logging.info(f'Subiendo el expediente {nif} a las cola {queue_name}')
    invokeOrquestrator_up(config_job, nif, report, queue_name)


if __name__ == '__main__':

    config = {
      "proccessConfiguration": {
        "name" : "pyservicio",
        "logFile" : "01_log_{}_{}.txt",
        "logLevel" : "INFO"
      },
      "projects": {
        "Colas_Sexpe": {
          "descripcion" : "Configuracion del proceso SEXPE,para que se encole cuando reciba el json en el directorio",
          "name": "sexpe",
          "localFolder" : "01_log_{}_{}.txt",
          "ConfigJob": {
            "urlOrquestador" : "https://orquestador.oesia.com",
            "tenant": "Default",
            "usuario" : "ejecucion",
            "credentials" : "yhkbkb8yuIj+mu",
            "nombrePaquete" : "Dividendo_digital",
            "nombreRobot" : "Robot 01 - Oesia",
            "queueName_validacion_dni" : "PRE058.01.JDE.SPX_Validacion_DNI",
            "queueName_validaciones" : "PRE058.02.JDE.SPX_validaciones",
            "queueName_no_validado" : "PRE058.03.JDE.SPX_DNI_no_validado",
            "queueName_validado": "PRE058.04.JDE.SPX_validado",
            "queueName_excepciones": "PRE058.05.JDE.SPX_excepciones",
            "queueName_excepciones_email": "PRE058.06.JDE.SPX_mail_excepciones",
            "queueName_prueba_01":"070.AUX.JDE",
            "queueName_obtenerDocumentoByCSV": "070.01_DEHESA-CSV_obtenerDocumentoByCSV",
            "queueName_DNI_JDE":"070.01.01.JDE.SPX DNI_API",
            "queueName_JDE.SPX_AEAT_IAE":"070.01.04.JDE.SPX_AEAT_IAE_API",
            "queueName_CORRIENTE_PAGOS_AEAT":"070.01.05.JDE.SPX_CORRIENTE_PAGOS_AEAT_API",
            "queueName_CORRIENTE_PAGOS_SS":"070.01.06.JDE.SPX_CORRIENTE_PAGOS_SS_API",
            "queueName_CORRIENTE_PAGOS_JDEX":"070.01.07.JDE.SPX_CORRIENTE_PAGOS_JDEX_API",
            "queueName_JDEX_EXCEPCIONES":"070.01.10.JDE.SPX_EXCEPCIONES",
            "queueName_formateo_expedientes": "PRE070.AUX.JDE.SPX.DATOS_EXPEDIENTE",
            "jobName": "Faulted"
          }
        }
      }
    }

    expedient_ids = ['24503', '10148', '11310', '29059']
    queue_name = 'prueba_conexion'
    config_job = config['projects']['Colas_Sexpe']['ConfigJob']
    for expedient_id in expedient_ids:
        report = {
            'id_expediente': expedient_id
        }
        upload_to_uipath(queue_name, config_job, None, report)

