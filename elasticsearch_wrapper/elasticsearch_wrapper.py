import datetime
from typing import Union
from elasticsearch import Elasticsearch
import json


class ElasticSearchWrapper:

    def __init__(self):
        with open('./Utils/config_elastic.json', encoding="utf-8") as json_file:
            self.ed = json.load(json_file)
        self.__connection = Elasticsearch(hosts=self.ed.get("host_nodes"),
                                          http_auth=(self.ed.get("user"), self.ed.get("password")),
                                          ca_certs=False,
                                          verify_certs=False,
                                          ssl_show_warn=False)
        self.project_name = 'nombre del proceso / repo'
        self.index = self.ed.get("index")

    def insert(self, index: str, body: dict) -> dict:
        return self.__connection.index(index=index, body=body)

    def make_elasticsearch_document(self,
                                    project_name: str,
                                    start_datetime: datetime,
                                    end_datetime: datetime,
                                    bank_name: str,
                                    pdf_name: str,
                                    CCLETTER: str,
                                    extracted_data: str,
                                    error: str,
                                    confianza: int,
                                    maquina: str) -> dict:
        return {
            'timestamp': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'proceso': project_name,
            'fecha_inicio': start_datetime,
            'fecha_fin': end_datetime,
            'banco': bank_name,
            'nombre_pdf': pdf_name,
            'CCLETTER': CCLETTER,
            'datos_extraidos': extracted_data,
            'error': error,
            'confianza': confianza,
            'maquina': maquina
        }

    def insert_extracted_data(self,
                              start_datetime: datetime,  # para saber cuanto ha tardado
                              end_datetime: datetime,
                              bank_name: str,
                              pdf_name: str,
                              CCLETTER:str,
                              extracted_data: str = None,
                              error: str = None,
                              confianza: int = None,
                              maquina: str = None,
                              project_name: str = None,
                              index: str = None) -> dict:
        if not project_name:
            project_name = self.project_name
        if not index:
            index = self.index

        document = self.make_elasticsearch_document(project_name, start_datetime, end_datetime, bank_name,
                                                    pdf_name, CCLETTER, extracted_data, error, confianza, maquina)
        index = index.format(datetime.date.today().isoformat())
        return self.insert(index, document)


# if __name__ == '__main__':
#     host_nodes = ''
#     user = ''
#     password = ''
#     index = "pre_kpmg_bancos_{}"
#     elasticsearch_wrapper = ElasticSearchWrapper(host_nodes, user, password)
#     # elasticsearch_wrapper.insert_extracted_data(...)
