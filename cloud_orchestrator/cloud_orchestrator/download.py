import logging
from .invokeOrquestrator import invokeOrquestrator_down


def download(queue_name, config_job):
    logger = logging.getLogger(__name__)
    logger.info(f'Buscando nuevos expedientes en la cola {queue_name}')
    return invokeOrquestrator_down(config_job, '', queue_name)
