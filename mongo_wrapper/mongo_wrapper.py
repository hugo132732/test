import pymongo
import datetime
from typing import List, Union
import json


class MongoWrapper:

    def __init__(self, collection="desarrollo"):
        if collection=="desarrollo":
            with open('./Utils/config_mongo.json', encoding="utf-8") as json_file:
                self.ed = json.load(json_file)
            self.connection = pymongo.MongoClient(self.ed.get("server"),
                                                  username=self.ed.get("usr"),
                                                  password=self.ed.get("pwd"),
                                                  authSource=self.ed.get("auth_source"),
                                                  authMechanism=self.ed.get("auth_mechanism"),
                                                  unicode_decode_error_handler=self.ed.get("unicode_decode_error_handler")
                                                  )
        elif collection=="estadisticas":
            with open('./Utils/config_mongo_estadisticas.json', encoding="utf-8") as json_file:
                self.ed = json.load(json_file)
            self.connection = pymongo.MongoClient(self.ed.get("server"),
                                                  username=self.ed.get("usr"),
                                                  password=self.ed.get("pwd"),
                                                  authSource=self.ed.get("auth_source"),
                                                  authMechanism=self.ed.get("auth_mechanism"),
                                                  unicode_decode_error_handler=self.ed.get("unicode_decode_error_handler")
                                                  )
        self.database = self.get_database(self.ed.get("database"))
        self.collection = self.get_collection(self.ed.get("collection"), self.database)

    def get_all_database_names(self) -> List[str]:
        return self.connection.list_database_names()

    def get_database(self, database_name: str) -> pymongo.database.Database:
        return self.connection[database_name]

    def get_all_collection_names(self, database: pymongo.database.Database) -> List[str]:
        return database.list_collection_names()

    def get_collection(
            self, collection_name: str, database: pymongo.database.Database = None
    ) -> pymongo.collection.Collection:
        if not database:
            database = self.database
        return database[collection_name]

    def get_all_documents(self, collection: pymongo.collection.Collection = None) -> pymongo.cursor.Cursor:
        if not collection:
            collection = self.collection
        return collection.find({})

    def get_documents_by_filter(
            self, collection: pymongo.collection.Collection = None, filters: tuple = None, sort_conditions: tuple = None
    ) -> pymongo.cursor.Cursor:
        if not collection:
            collection = self.collection
        if filters and sort_conditions:
            return collection.find(*filters).sort(sort_conditions)
        if filters:
            return collection.find(*filters)
        if sort_conditions:
            return collection.find({}).sort(sort_conditions)
        return collection.find({})

    def update_many(
            self, update_instruction: dict, conditions: dict = None, collection: pymongo.collection.Collection = None
    ) -> pymongo.results.UpdateResult:
        if not collection:
            collection = self.collection
        if not conditions:
            conditions = {}
        return collection.update_many(conditions, update_instruction)

    def insert_one(
            self, doc: dict, collection: pymongo.collection.Collection = None
    ) -> pymongo.results.InsertOneResult:
        if not collection:
            collection = self.collection
        return collection.insert_one(doc)

    def insert_extracted_data(self,
                              bank_name: str,
                              pdf_name: str,
                              last_commit_hash: str,
                              extracted_data: str,
                              error:str,
                              CCLETTER: str,
                              confianza: int,
                              collection: pymongo.collection.Collection = None,
                              execution_date: Union[datetime.datetime, str] = None,
                              extra_data: dict = None) -> pymongo.results.InsertOneResult:
        formatted_doc = {"bank_name": bank_name,
                         "pdf_name": pdf_name,
                         "last_commit_hash": last_commit_hash,
                         "extracted_data": extracted_data,
                         "error": error,
                         "execution_date": execution_date or datetime.datetime.now(),
                         "CCLETTER":CCLETTER,
                         "confianza":confianza}
        if extra_data:
            formatted_doc = {**formatted_doc, **extra_data}
        if not collection:
            collection = self.collection
        return self.insert_one(formatted_doc, collection)

    def insert_estadisticas(self,
                            bank_name: str,
                            pdf_name: str,
                            execution_date: Union[datetime.datetime, str] = None,
                            collection: pymongo.collection.Collection = None,
                            tesseract_dict: dict = None,
                            extra_data: dict = None) -> pymongo.results.InsertOneResult:
        formatted_doc = {"bank_name": bank_name,
                         "pdf_name": pdf_name,
                         "execution_date": execution_date or datetime.datetime.now(),
                         "tesseract_dict":tesseract_dict
                         }
        if extra_data:
            formatted_doc = {**formatted_doc, **extra_data}
        if not collection:
            collection = self.collection
        return self.insert_one(formatted_doc, collection)

# if __name__ == '__main__':
#
#     # server = ''
#     # usr = ''
#     # pwd = ''
#     mongo_wrapper = MongoWrapper(server, usr, pwd)
#     mongo_wrapper.insert_extracted_data()
