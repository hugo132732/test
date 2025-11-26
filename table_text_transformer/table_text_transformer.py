import json
import re


class TableTextTransformer:

    def __init__(self,
                 banco: str
                 ):
        with open('./Utils/dict_reemplazos.json', encoding="utf-8") as json_file:
            d = json.load(json_file)
        self.d = d.get("tablas", {})

    def sustituir_en_cada_fila(self, csv_string):
        d = self.d
        if d:
            # pattern = r'|'.join(f'({k})' for k in d)
            pattern = r'|'.join(k for k in d)
            # pattern = re.compile("|".join(map(re.escape, d.keys())))
            # csv_string02 = pattern.sub(lambda match: d[match.group(0)], csv_string, flags=re.MULTILINE)
            return re.sub(pattern, lambda m: d.get(m.group()), csv_string, flags=re.MULTILINE)
        else:
            return csv_string
