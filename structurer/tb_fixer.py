import pandas as pd
import json
import logging

class Fixer:
    def __init__(self,
                 tb: pd.DataFrame,
                 banco: str,
                 verbose: bool,
                 table_name: str
                 ):
        logger = logging.getLogger(__name__)
        with open('./structurer/config_tb_fixers.json', encoding='utf-8') as json_file:
            d = json.load(json_file)
            # los nombres de tabla deben estar escritos como el start de dict_detect_tablas.json pero en minusculas y sin tokens de regex
        self.d = d
        self.banco = banco
        self.verbose = verbose
        self.df = tb
        # self.config_struct = d.get(banco).get(table_name)
        try:
            self.generic_fixers = d.get(banco).get("prev_transforms", [])
            self.generic_fixers_post = d.get(banco).get("post_transforms", [])
            self.specific_fixers = d.get(banco).get(table_name, [])
            self.fixers = self.generic_fixers + self.specific_fixers + self.generic_fixers_post
        except AttributeError as ex:
            logger.info("Revisar diccionario config_tb_fixers, no se ha encontrado transformaciones de tabla para el banco {}".format(banco))
        self.table_name = table_name

    def change_to_Saldo_USD(self):
        if self.banco == "santander|bsch":
            for index, row in self.df.iloc[0:1, -2:].iterrows():
                if row.str.contains("USD").any():
                    self.df.columns = self.df.columns.str.replace('Saldo_EUR', 'Saldo_USD')

        return self.df

    def remove_previous_headers(self):
        for index, row in self.df.loc[0:1,:].iterrows():
            if row.str.contains(self.table_name, case=False).any():
                self.df.drop(labels=index, axis=0, inplace=True)

        return self.df

    def remove_TOTAL_row(self):
        if self.df.iloc[-1, :].str.contains('TOTAL').any():
            self.df = self.df[:-1]

        return self.df
