from cloud_orchestrator import download, upload_to_uipath
from config_reader import cloud_orchestrator_config

if __name__ == '__main__':
    upload_to_uipath(
        queue_name=cloud_orchestrator_config['queue_names']['prueba_conexion'],
        config_job=cloud_orchestrator_config['connection'],
        nif='prueba',
        report={'Path_PDF': 'in\\PDF\\CCELETTER0246788_BANKINTER.pdf'}
    )
    # report = download(
    #     queue_name=cloud_orchestrator_config['queue_names']['prueba_conexion'],
    #     config_job=cloud_orchestrator_config['connection']
    # )
    # print(report)
