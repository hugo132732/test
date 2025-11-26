import pandas as pd
import json
import logging

class Structurer:
    def __init__(self,
                 tb: pd.DataFrame,
                 banco: str,
                 verbose: bool,
                 table_name: str
                 ):
        logger = logging.getLogger(__name__)
        with open('./structurer/config_tb_structure.json', encoding='utf-8') as json_file:
            d = json.load(json_file)
            # los nombres de tabla deben estar escritos como el start de dict_detect_tablas.json pero en minusculas y sin tokens de regex
        self.colNamesSucces = None
        self.d = d
        self.banco = banco
        self.verbose = verbose
        self.df = tb
        self.config_struct = d.get(banco).get(table_name).get("col_name_to_info")
        try:
            self.colNamesSucces = True
            self.df.columns = list(self.config_struct.keys())
        except ValueError as ex:
            self.colNamesSucces = False
        self.table_id = table_name
        self.table_name = d.get(banco).get(table_name).get("table_name")

    # Si una columna tiene siempre una fila -> single_line: true, multiline: false
    # Si una columna es susceptible de tener una celda con varias filas -> single_line: true, multiline: true
    # Si una columna siempre todas sus celdas tienen varias filas -> single_line: false, multiline: true
        
    # def join_breaklined_text(self): # version en la que se pide que el resto de columnas esten vacias para subir el texto a la anterior fila
        # multiline_cols = [col for col in self.df.columns if self.config_struct.get(col).get("is_multiline") is True]
        # singleline_cols = [col for col in self.df.columns if self.config_struct.get(col).get("is_multiline") is False]
        # for col in multiline_cols:
        #     for index, row in self.df.iterrows():
        #         if self.df.loc[index, self.df.columns != col].isnull().all():
        #             self.df.loc[(index - 1), col] = str(self.df.loc[(index - 1), col]) + ' ' + str(self.df.loc[(index), col])
        #             self.df.drop(labels=index, axis=0, inplace=True)
        #
        # return self.df

    def join_breaklined_text(self): # version en la que SOLO se pide que todas las columnas single esten vacias para subir el texto a la anterior fila
        multiline_cols = [col for col in self.df.columns if self.config_struct.get(col).get("is_multiline") is True]
        singleline_cols = [col for col in self.df.columns if self.config_struct.get(col).get("is_multiline") is False]
        for col in multiline_cols:
            for index, row in self.df.iterrows():
                if self.df.loc[index,singleline_cols].isnull().all():
                    self.df.loc[(index - 1), col] = str(self.df.loc[(index - 1), col]) + ' ' + str(self.df.loc[(index), col])
                    self.df.drop(labels=index, axis=0, inplace=True)

        return self.df




