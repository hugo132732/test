import json
import regex as re
import pandas as pd
from io import StringIO
from producto import most_frequent


class Producto:

    def __init__(self,
                 csv_string: str = None,
                 df=None
                 ):
        with open('./Utils/definicion_columnas.json', encoding='utf-8') as json_file:
            d = json.load(json_file)
        self.d = d
        # self.nombre_producto = self.obtener_producto(csv_string)[0]
        # self.cabeceras = self.obtener_producto(csv_string)[1]
        with open('./Utils/dict_reemplazos.json', encoding='utf-8') as json_file:
            reemplazos = json.load(json_file)
        with open('./Utils/patterns_columnas.json', encoding='utf-8') as json_file:
            col_patterns = json.load(json_file)
        self.reemplazos = reemplazos
        self.col_patterns = col_patterns
        if csv_string:
            self.csv_string = csv_string
            self.csv_stringIO = StringIO(csv_string)
        if df is None:
            self.df = pd.read_csv(self.csv_stringIO, sep=";", dtype=object)
        else:
            self.df = df

    def obtener_producto(self):
        if self.d is None:
            return None, None
        d = self.d.get("cabeceras")
        if d:
            for k, v in d.items():
                for i in v:
                    if i in self.csv_string:
                        return k, v
            return None, None
        else:
            return None, None

    def convertir_a_dataframe(self, cabeceras, nom_producto):
        d = self.d.get("parametros").get(nom_producto)

        rows = []
        for i, row in enumerate(self.csv_string.splitlines()):
            for cab in cabeceras:
                if cab in row:
                    rows.append(i)
            if len(rows) >= 3:
                break
        inicio = most_frequent.most_frequent(rows)

        df = pd.read_csv(self.csv_stringIO, sep=";", names=cabeceras, skiprows=inicio + 1, dtype=object)
        tipos = d["tipos"]
        return df, tipos

    def obtenerTipos(self, cabeceras):
        # d = self.d
        tipos = [""] * len(cabeceras)  # creamos una lista de la misma longitud que cabeceras, y luego se ira reemplazando cada posicion, por su tipo, si no encuentra ninguna coincidencia se queda string vacio
        for ix, cab in enumerate(cabeceras):
            cab = cab.strip()
            cab = re.sub(r'^\W+|\W+$', '', cab)  # limpiamos lo que sean caracteres por delante y por detras, porque nos encontramos '. Descripción Contrapartida'
            for k, v in self.d.items():
                pattern = r'|'.join(str("(" + item + "){e<=1}") for item in v)
                tipo = re.search(pattern, cab, flags=re.DOTALL | re.IGNORECASE)
                if tipo:
                    tipos[ix] = k
                    break
            if tipos[ix] == "":
                # A PARTIR DE AQUI BUSCAMOS POR PARECIDO DE DATOS
                # el diccionario es mejor que este creado de mas restrictivo a menos, porque sino siempre te va a decir que es un string antes que una currency_
                scoring = []
                for label, value in self.df.iloc[:,ix].dropna().items():
                    for k, v in self.col_patterns.items():
                        if re.search(v, value):
                            scoring.append(k)
                            break
                scoring = [x for x in scoring if x != ""]
                if len(scoring) >= 2:
                    tipos[ix] = most_frequent.most_frequent(scoring)
        return tipos

    def num_(self, celda):
        d = self.reemplazos.get("columnas").get("num_")
        if d:
            for k, v in d.items():
                pattern = r'|'.join(i for i in v)
                celda = re.sub(pattern=pattern, repl=k, string=celda)
                celda = re.sub(r'[^\d/-]+', "", celda)  # ya se sustituyen los espacios por nada con el diccionario, asi que no hace falta hacer strip
                if celda == "":
                    celda = "BS"
                return celda

    def currency_(self, celda):
        d = self.reemplazos.get("columnas").get("currency_")
        celda = celda.upper()
        if d:
            for k, v in d.items():
                pattern = r'|'.join(i for i in v)
                celda = re.sub(pattern, k, celda)
                return celda.strip()

    def str_(self, celda):
        return celda

    def date_(self, celda):
        celda = celda.replace(" ", "")
        # celda = re.sub(r'[^\d/\.:]+', "", celda)
        for i in [2,5]: # las posiciones donde debe haber barra
            if len(celda)>i:
                if celda[i].isdigit():
                    celda = insert_str_index(celda, index=i-1, replacement='/')  # si en las posiciones que debe haber una barra, hay un digito, insertamos una barra
                elif celda[i] != "/":
                    celda = replace_str_index(celda, index=i, replacement='/')  # si cualquier cosa distinta de barra, reemplazamos por barra
        return celda

    def importe_(self, celda):
        celda = celda.strip()
        celda = re.sub(r'[^\d\.,]+', "", celda)
        if len(celda) > 3:
            if celda[-3] in [".", " "]:  # basandonos en lo que haya en la tercera posicion empezando por el final, actuamos
                celda = replace_str_index(celda, index=-3, replacement=',')  # si hay punto o espacio, reemplazamos por coma
            if celda[-3].isdigit():
                celda = insert_str_index(celda, index=-3, replacement=',')  # si hay un digito, sera porque se ha comido la coma, e insertamos una coma
            parte_entera = re.sub(",", ".", celda[:-3])  # en la parte entera reemplazamos todas las comas por puntos. tambien podemos hacer que cada 3 posiciones compruebe y ponga punto
            for i in range(-4, -len(parte_entera)-1, -4):
                if parte_entera[i] in [",", " "]:  # basandonos en lo que haya en la tercera posicion empezando por el final, actuamos
                    parte_entera = replace_str_index(parte_entera, index=len(parte_entera) + i, replacement='.')  # si hay coma o espacio, reemplazamos por punto
                if parte_entera[i].isdigit():
                    parte_entera = insert_str_index(parte_entera, index=len(parte_entera) + i, replacement='.')  # si hay un digito, sera porque se ha comido la coma, e insertamos un punto
            celda = '%s%s' % (parte_entera, celda[-3:])
            return celda
        else:
            return celda

    def interes_decimales(self, celda):
        celda = celda.strip()
        celda = re.sub(r'[^\d\., ]+', "", celda)
        iter = re.finditer(r"[.,]", celda)  # buscamos apariciones de coma o punto
        idxs = [m.start(0) for m in iter]  # obtenemos sus posiciones
        if idxs:
            idx = idxs[-1]  # nos quedamos con la posicion de la ultia, que ha de ser la de los decimales
            celda = replace_str_index(celda, index=idx, replacement=',')  # sea lo que sea, la reemplazamos por coma
        return celda

    def importe_con_divisa_(self, celda):
        celda = celda.strip()
        celda = re.sub(r' +', " ", celda)  # sustituimos varios espacios por uno
        iter = re.finditer(r" ", celda)  # buscamos apariciones de espacio
        idxs = [m.start(0) for m in iter]  # obtenemos sus posiciones
        if idxs:
            idx = idxs[-1]  # nos quedamos con la posicion de la ultima aparicion de espacio
            numero = celda[:idx]
            divisa = celda[idx:]
            numero = self.importe_(numero, "")
            divisa = self.currency_(divisa, "")
            celda = '%s%s%s' % (numero, " ", divisa)
        return celda


def replace_str_index(text, index=0, replacement=''):
    return '%s%s%s' % (text[:index], replacement, text[index + 1:])


def insert_str_index(text, index, replacement):
    return '%s%s%s' % (text[:index + 1], replacement, text[index + 1:])
