import regex as re
import numpy as np
import json
import pandas as pd


class Parser:
    def __init__(self,
                 text: str,
                 banco: str
                 ):
        with open('./Utils/dict_detect_tablas.json', encoding='utf-8') as json_file:
            d = json.load(json_file)
        self.d = d
        self.text = text
        self.banco = banco
        self.start_list = d.get(banco).get("start")
        self.stop_list = d.get(banco).get("stop")

    def parse_table(self):
        df_list = []
        for start, stop in zip(self.start_list, self.stop_list):
            start = re.sub(r'\s+', '\s+', start) # sustituyo espacios por la regex de 1 o mas espacios, para que encuentre las palabra clave "Cuentas a la vista" independientemente de cuantos espacios haya entre sus elementos
            # match = re.search(r'(?<=\n)([^\n\w]*)(' + start + '){e<=2}(.+?)' + stop + '(.+?)(?:\n)', string=self.text, flags=re.DOTALL|re.IGNORECASE) # lo de antes del start es para que coja los espacios que hay en esa linea antes de la palabra
            match = re.search(r'(?<=\n)([^\n\w]*)(' + start + '){e<=2}(.+?)(?=\n[^\n]*' + stop + ')', string=self.text, flags=re.DOTALL | re.IGNORECASE) # con esta version dejamos fuera la fila de TOTAL
            if match is None:
                continue
            table_string = match.group()

            print("#"*30)
            print(table_string)

            lines = table_string.split("\n")
            lines_clean = [re.sub(r'(\s[^a-zA-Z0-9 ]+\s)', lambda match: ' ' * len(match.group(1)), line, flags=re.MULTILINE) for line in lines] # eliminamos caracteres sueltos: secuencias como: espacio - + | espacio, segudio de algo que no sea numero. Esto ultimo por si es un signo de positivo o negativo, que no lo sustituya

            # si el caracter anterior al espacio es un numero, lo de despues debe no ser un numero.

            csvString = [re.sub(r'(?<=(\d)\s{2,})(?=[A-Za-z])|(?<=([A-Za-z])\s{2,})(?=\d)|(?<=\s{3,})(?=[a-zA-Z0-9])|'
                                r'(?<=([0-9,.-]{3,})\s{1,})(?=[A-Za-z]{3,})|(?<=([A-Za-z]{3,})\s{1,})(?=[0-9,.-]{3,})', ";", line, flags=re.MULTILINE) for line in lines_clean] # con esto exiges que haya dos espacio y que lo de antes y lo de despues de los espacios sea de distinta categoria. O 3 espacios

            # split y convertir a dataframe
            csvString2 = [line for line in csvString if "TOTAL" not in line] # Esto hay que hacerlo antes de convertir cada linea en una lista, que es el siguiente paso
            csvString2 = [line.split(';') for line in csvString2]

            csvString2 = [[txt.strip() for txt in line] for line in csvString2]
            num_col = max([len(i) for i in csvString2])

            try:
                # headers = csvString2.pop(0)
                headers = csvString2[0]
                headers = headers + [''] * (num_col - len(headers))
                df = pd.DataFrame(csvString2[1:], columns=headers, dtype=str)
                df.replace(r'^\s*$', np.nan, regex=True, inplace=True)
                df = df.fillna(value=np.nan)
                df.dropna(how="all", inplace=True)
                df.dropna(axis=1, how="all", inplace=True)
                df = df.fillna(value="")
                # df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)

                df_list.append((df, match.group()))
            except ValueError as ex:
                df_list.append((csvString2, match.group()))
        return df_list
