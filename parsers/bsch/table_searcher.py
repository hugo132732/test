import regex as re
import numpy as np
import json
import pandas as pd
import pytesseract
import os
import cv2
from img import funciones_aux as aux
import logging
from table_parser import ScanTableParser
from typing import List, Dict
from pathlib import Path
from PIL import Image


###########################################################################################
def group_df_by_lines(df) -> pd.DataFrame:
    # TODO CREO QUE SERIA INTERESANTE ORDENAR EL DATAFRAME AQUI IGUAL QUE EN search_tb_coords_v3, si es que funciona bien allí
    ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False) \
        .agg({'top': 'min', 'left': 'min'}) \
        .rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
    df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
    df = df.sort_values(['top_by_line', 'left_by_line', 'word_num'], ascending=[True, True, True])
    y_tolerance = df[df['text'].str.len() > 2]['height'].mean() // 2
    df = ScanTableParser._custom_df_sort_with_tolerance_in_y(df, y_tolerance)

    df = df[(df.conf != -1)]  # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
    df = df[(df.text != " ")]  # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
    df = df[(df.top != 0)]
    if df.empty:
        return df
    df = df[df.text.str.contains('[A-Za-z0-9€$/]')]  # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura
    if df.empty:
        return df
    avg_text_height = df['height'].mean()
    y_tolerance = avg_text_height / 3
    df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > y_tolerance
    any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
    df['fila'] = (df['prev_top_change'] & any_BPL).cumsum()
    df["right"] = df["left"] + df["width"]
    df["bottom"] = df["top"] + df["height"]
    df_by_lines_ori = df.groupby(['fila', 'level']) \
        .agg(
        left=('left', 'min'),
        top=('top', 'min'),
        bottom=('bottom', 'max'),
        right=('right', 'max'),
        text=('text', lambda x: ' '.join(x)),
        conf=('conf', lambda x: x.astype(int).sum()),
        top_mean=('top', 'mean')
    ) \
        .reset_index()
    df_by_lines_ori = df_by_lines_ori[df_by_lines_ori.text.str.contains('[A-Za-z0-9€$/]')]  # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura
    if df_by_lines_ori.empty:
        return df_by_lines_ori
    df_by_lines_ori['prev_top_mean'] = df_by_lines_ori['top_mean'].shift(1)
    df_by_lines_ori['diff_vs_prev_top'] = abs(df_by_lines_ori['top_mean'] - df_by_lines_ori['prev_top_mean'])
    df_by_lines_ori['delta_prev'] = df_by_lines_ori['diff_vs_prev_top'] > (df_by_lines_ori['diff_vs_prev_top'].shift(1) * 6)
    df_by_lines_ori['prev_bottom'] = df_by_lines_ori['bottom'].shift(1)
    df_by_lines_ori['next_conf'] = df_by_lines_ori['conf'].shift(-1)
    return df_by_lines_ori


def search_sections(img, starter_to_section_info: Dict[str, str], stoppers: List[str]) -> List[dict]:
    logger = logging.getLogger(__name__)

    df_orig = pd.DataFrame(pytesseract.image_to_data(img, lang="spa+eng", config="--psm 4", output_type=pytesseract.Output.DICT))
    df = df_orig.copy()
    df_by_lines = group_df_by_lines(df)

    found_starters = []
    found_stoppers = []

    for section_starter, section_info in starter_to_section_info.items():
        matched_rows = df_by_lines[df_by_lines['text'].str.contains(section_starter, case=False)]
        for idx, row in matched_rows.iterrows():
            top, bottom = row['top'], row['bottom']
            found_starters.append({**section_info,
                                   'top': top,
                                   'bottom': bottom,
                                   'starter': section_starter})

    for section_stopper in stoppers:
        matched_rows = df_by_lines[df_by_lines['text'].str.contains(section_stopper)]
        for idx, row in matched_rows.iterrows():
            top, bottom = row['top'], row['bottom']
            found_stoppers.append({'top': top,
                                   'bottom': bottom,
                                   'stopper': section_stopper})

    found_sections = []
    all_bottoms = [d['bottom'] for d in [*found_starters, *found_stoppers]] + [df_by_lines['bottom'].max()]
    for found_starter in found_starters:
        section_top = found_starter['top']
        starter_bottom = found_starter['bottom']
        bottom_candidates = filter(lambda bottom: bottom > starter_bottom, all_bottoms)
        section_bottom = min(bottom_candidates)
        found_sections.append({**found_starter,
                               'top': section_top,
                               'bottom': section_bottom})

    return found_sections
###########################################################################################


class PageSplitter:

    @classmethod
    def divide_by_sections(cls, imgs, paths, starter_to_section_info: Dict[str, str], stoppers: List[str]):
        _, img, path = cls.mix_all_pages_in_one(imgs, paths)[0]
        imgs_folder = Path(path).parent
        sections_info = search_sections(img, starter_to_section_info, stoppers)
        if not sections_info:
            yield None, img, path
        else:
            for section_info in sections_info:
                top, bottom = section_info['top'], section_info['bottom']
                section_img = img[top:bottom,]
                section_img_path = str(imgs_folder.joinpath(f'{section_info["id"]}.png'))
                cv2.imwrite(section_img_path, section_img)
                yield section_info['idx'], section_img, section_img_path

    @classmethod
    def mix_all_pages_in_one(cls, imgs, paths, *args):
        img = cls.__concat_imgs_vertically(imgs)
        resized_img = Searcher._resize_big_img(img, Searcher._max_ocr_height, Searcher._max_ocr_width)
        return [(None, resized_img, paths[0])]

    @staticmethod
    def default_page_splitter(imgs, paths, *args):
        for img, path in zip(imgs, paths):
            yield None, img, path

    @classmethod
    def __concat_imgs_vertically(cls, imgs):
        max_img_width = max(map(lambda img: img.shape[1], imgs))
        full_img = cls.__expand_width(imgs[0], max_img_width)
        for img in imgs[1:]:
            full_img = np.concatenate((full_img, cls.__expand_width(img, max_img_width)), axis=0)
        return full_img

    @staticmethod
    def __expand_width(img, target_width):
        diff_width = target_width - img.shape[1]
        left_margin_width = diff_width // 2
        right_margin_width = (diff_width // 2) + (1 if (diff_width % 2 == 1) else 0)
        left_margin = np.zeros((img.shape[0], left_margin_width), dtype=img.dtype)
        right_margin = np.zeros((img.shape[0], right_margin_width), dtype=img.dtype)
        img = np.concatenate((left_margin, img), axis=1)
        img = np.concatenate((img, right_margin), axis=1)
        return img



class Searcher:

    __bank_name_to_page_splitter = {
        'abanca': PageSplitter.mix_all_pages_in_one,
        'bankinter': PageSplitter.mix_all_pages_in_one,
        'la_caixa|caixabank': PageSplitter.divide_by_sections
    }

    _max_ocr_height, _max_ocr_width = 32767, 32767

    def __init__(self,
                 transformed_imgs,
                 banco: str,
                 paths: list,
                 verbose: bool
                 ):
        with open('./Utils/dict_detect_tablas.json', encoding='utf-8') as json_file:
            d = json.load(json_file)
            # el diccionario de deteccion de tablas puede estar definido con palabras de final, o con la lista de stops vacía, en cuyo caso se buscará el final mediante principio de siguiente tabla o aparición de conf -1 y level 2
        self.d = d
        self.transformed_imgs = transformed_imgs
        self.paths = paths
        self.banco = banco
        self.start_list = list(d.get(banco).get("starter_to_table_id").keys())
        self.table_id_list = list(d.get(banco).get("starter_to_table_id").values())
        self.stop_list = d.get(banco).get("stoppers")
        self.verbose = verbose

    def __search_last_row_before_table(self, df_by_lines):
        date_regex = '[0-9]{1,2} *de *[a-z] *de *[0-9]{4}'
        indexes = df_by_lines.index[df_by_lines['text'].str.contains(date_regex, case=False)]
        min_index = indexes.min()
        if min_index == 2:
            return df_by_lines.iloc[2]
        return df_by_lines.iloc[1]

    def __cut_images(self, cut_factors: List[float], images: List[np.array]) -> List[np.array]:
        x1_cut_factor, y1_cut_factor, x2_cut_factor, y2_cut_factor = cut_factors
        cut_images = []
        for img in images:
            x1, y1, y2, x2 = 0, 0, *img.shape
            width, height = (x2 - x1), (y2 - y1)
            new_x1 = x1 + int(width * x1_cut_factor)
            new_y1 = y1 + int(height * y1_cut_factor)
            new_x2 = x2 - int(width * x2_cut_factor)
            new_y2 = y2 - int(height * y2_cut_factor)
            cropped_page = img[new_y1:new_y2, new_x1:new_x2]
            cut_images.append(cropped_page)
        return cut_images

    @staticmethod
    def _resize_big_img(img: np.array, max_height: int, max_width: int) -> np.array:
        img_height, img_width = img.shape
        if (img_height <= max_height) and (img_width <= max_width):
            return img

        if (img_height - max_height) > (img_width - max_width):
            factor = max_height / img_height
        else:
            factor = max_width / img_width
        new_height = int(img_height * factor)
        new_width = int(img_width * factor)
        return cv2.resize(img, (new_width, new_height))

    def search_tables(self):
        logger = logging.getLogger(__name__)

        if self.banco.lower() == 'abanca':
            zero_cut_factor = 0
            x1_cut_factor = 0.064
            cut_factors = [x1_cut_factor, zero_cut_factor, zero_cut_factor, zero_cut_factor]
            self.transformed_imgs = self.__cut_images(cut_factors, self.transformed_imgs)

        last_table_id = None
        results = []
        starter_to_section_info = self.d['section_word_delimiters'].get(self.banco, {}).get('starter_to_section_info')
        stoppers = self.d['section_word_delimiters'].get(self.banco, {}).get('stoppers')
        splitter = self.__bank_name_to_page_splitter.get(self.banco, PageSplitter.default_page_splitter)
        for numPag, (section_id, img, path) in enumerate(splitter(self.transformed_imgs, self.paths, starter_to_section_info, stoppers)):
            numPag += 1
            pc = []  # puntos_corte_inter_tablas
            d = {}
            directory, filename = os.path.split(path)
            resized_img = self._resize_big_img(img, self._max_ocr_height, self._max_ocr_width)
            df_orig = pytesseract.image_to_data(resized_img,
                                                lang="spa+eng",
                                                config="--psm 4",
                                                output_type=pytesseract.Output.DICT)
            df_orig = pd.DataFrame(df_orig)
            df = df_orig.copy()

            # TODO CREO QUE SERIA INTERESANTE ORDENAR EL DATAFRAME AQUI IGUAL QUE EN search_tb_coords_v3, si es que funciona bien allí
            ordering_df = df.groupby(['block_num', 'par_num', 'line_num'], as_index=False).agg({'top': 'min',
                                                                                                'left': 'min'}).rename(columns={'top': 'top_by_line', 'left': 'left_by_line'})
            df = pd.merge(df, ordering_df, on=['block_num', 'par_num', 'line_num'], how="inner")
            # ordenar por top_by_line, left_by_line, word_num
            df = df.sort_values(['top_by_line', 'left_by_line', 'word_num'], ascending=[True, True, True])
            y_tolerance = df[df['text'].str.len() > 2]['height'].mean() // 2
            df = ScanTableParser._custom_df_sort_with_tolerance_in_y(df, y_tolerance)

            df = df[(df.conf != -1)]  # quitamos los que tienen confianza -1, que corresponden a saltos de linea y salto de párrafo
            df = df[(df.text != " ")]  # quitamos los que son un espacio vacío porque sesgan el análisis, ya que tienen el ancho muy largo
            df = df[(df.top != 0)]
            if df.empty:
                continue
            df = df[df.text.str.contains('[A-Za-z0-9€$/]')]  # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura
            if df.empty:
                continue
            avg_text_height = df['height'].mean()
            y_tolerance = avg_text_height / 3
            df['prev_top_change'] = (df['top_by_line'] - df['top_by_line'].shift(1)) > y_tolerance
            any_BPL = df[['block_num', 'par_num', 'line_num']].diff().any(axis=1)
            df['fila'] = (df['prev_top_change'] & any_BPL).cumsum()

            df["right"] = df["left"] + df["width"]
            df["bottom"] = df["top"] + df["height"]
            df_by_lines_ori = df.groupby(['fila', 'level']).agg(
                                                left = ('left', 'min'),
                                                top =('top', 'min'),
                                                bottom = ('bottom', 'max'),
                                                right = ('right', 'max'),
                                                text =('text', lambda x: ' '.join(x)),
                                                conf =('conf', lambda x: x.astype(int).sum()),
                                                top_mean= ('top', 'mean')
                                                ).reset_index()
            df_by_lines_ori = df_by_lines_ori[df_by_lines_ori.text.str.contains('[A-Za-z0-9€$/]')] # nos quedamos con caracteres de interés. Habrá que incluir otros, pero el objetivo es quitar basura
            if df_by_lines_ori.empty:
                continue
            # df_by_lines_ori['next_conf'] = df_by_lines_ori['conf'].shift(-1)
            # df_by_lines_ori['next_conf02'] = df_by_lines_ori['conf'].shift(-2)
            df_by_lines_ori['prev_top_mean'] = df_by_lines_ori['top_mean'].shift(1)
            df_by_lines_ori['diff_vs_prev_top'] = abs(df_by_lines_ori['top_mean'] - df_by_lines_ori['prev_top_mean'])
            df_by_lines_ori['delta_prev'] = df_by_lines_ori['diff_vs_prev_top'] > (df_by_lines_ori['diff_vs_prev_top'].shift(1) * 6)
            df_by_lines_ori['prev_bottom'] = df_by_lines_ori['bottom'].shift(1)
            df_by_lines_ori['next_conf'] = df_by_lines_ori['conf'].shift(-1)
            if self.verbose:
                nom_excel = filename[:-4] + ".xlsx"
                folder = os.path.join(path.rsplit('.',1)[0], "searchTablesStats")
                if not os.path.exists(folder):
                    os.makedirs(folder)
                df_by_lines_ori.to_excel(os.path.join(folder, nom_excel))

            banco_name = re.sub(r'([^\s\w_#\.])+', '', self.banco)
            if len(self.stop_list) == 0: # si la lista de stops está vacía,entonces vamos al metodo de buscar los finales mediante el inicio de la siguiente tabla
                beginings = []
                tbIndex = 0
                match = None
                for start, table_id in zip(self.start_list, self.table_id_list):
                    start_ori = start
                    start = re.sub(r'\s+', '\s+', start) # sustituye un o mas espacios, por la expresion uno o mas espacios, para que encuentre independientemente de que hay dos espacios entre las palabras
                    # start = r'' + start + '$' # para que encuentre final de palabra, y no confunda avales con avalistas
                    for index, row in df_by_lines_ori.iterrows():
                        match = re.search(r'(' + start + '){e<=1}', string=row.text, flags=re.IGNORECASE)
                        if match:
                            x = row.left
                            y = row.top
                            if not any(map(lambda t: t[2] == table_id, beginings)):
                                beginings.append((row.top, start_ori, table_id))
                                last_table_id = table_id
                beginings.sort(key=lambda tup: tup[0])
                if (not beginings) and (self.banco.lower() == 'bbva') and (last_table_id == 'observaciones'):
                    beginings.append((0, start_ori, table_id))
                    x1, y1 = 0, 0
                    y2, x2 = img.shape
                    pc.append((x1, y1, x2, y2))
                    tabla_recortada = img[y1:y2, x1:x2]
                    itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, last_table_id, section_id, numPag)
                    while itemName[:9] in [item[:9] for item in list(d.keys())]:
                        tbIndex += 1
                        itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, last_table_id, section_id, numPag)
                    d[itemName] = tabla_recortada
                    tbIndex += 1
                elif (not beginings) and (self.banco.lower() == 'santander|bsch') and (last_table_id == 'informacion_de_intervinientes'):
                    last_row_before_table = self.__search_last_row_before_table(df_by_lines_ori)
                    x1, y1 = 0, last_row_before_table['bottom']
                    y2, x2 = img.shape
                    pc.append((x1, y1, x2, y2))
                    tabla_recortada = img[y1:y2, x1:x2]
                    itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, last_table_id, section_id, numPag)
                    while itemName[:9] in [item[:9] for item in list(d.keys())]:  # comprueba si ya hay un elemento en el diccionario de esta pagina con el mismo numero de orden. Se hacen los slices para comprobar solo la primera parte, ya que luego se agregó mas datos a la nomenclatura
                        tbIndex += 1
                        itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, last_table_id, section_id, numPag)
                    d[itemName] = tabla_recortada
                    tbIndex += 1
                else:
                    for numTabla, beg_and_start in enumerate(beginings):
                        beg = beg_and_start[0]
                        table_id = beg_and_start[2]
                        # start_name = beg_and_start[1]
                        #
                        # start_name = prepare_name_for_filename(start_name)

                        y = beg
                        index = df_by_lines_ori.index[df_by_lines_ori['top'] == beg][0]
                        df_tmp = df_by_lines_ori.loc[(index+2):]
                        break_lines = list(map(int, df_tmp[df_tmp['delta_prev'] == True]["prev_bottom"].tolist()))
                        break_lines.sort()
                        candidate_endings = [end[0] for end in beginings if end[0] > beg]
                        m = 15
                        if len(candidate_endings) > 0: # esta comprobacion es para ver si no hay ningun inicio de tabla posterior, y entonces debemos buscar un salto de linea.
                            y2 = min(candidate_endings)
                        else:
                            candidate_break_lines = [bl+m for bl in break_lines if bl > beg] # se pone margin aqui, pero no en los finales de tabla que se detectan por incio de la siguiente
                            if len(candidate_break_lines)>0:
                                y2 = min(candidate_break_lines)
                            else:
                                y2 = img.shape[0]  # si tampoco hay ninguna salto de linea, entonces el final de tabla sera el final de la pagina
                        x2 = img.shape[1] # x2 debe ser el ancho maximo de la pagina aprovechandonos de que las tablas siempre ocupan el ancho completo
                        pc.append((x, y, x2, y2))
                        min_row = max(y-m, 0)
                        tabla_recortada = img[min_row:y2, :]
                        itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, table_id, section_id, numPag)
                        while itemName[:9] in [item[:9] for item in list(d.keys())]:
                            tbIndex += 1
                            itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, table_id, section_id, numPag)
                        d[itemName] = tabla_recortada
                        tbIndex += 1

                    # margin
                    # Image.fromarray(tabla_recortada).show()

                    # from text_localization import text_localization
                    # located_img = text_localization(df_orig, image=img.copy(), min_conf=-1)
                    # Image.fromarray(located_img).show()


            else:  # si la lista de stops contiene algo, buscaremos finales de tabla por palabra clave. Cada inicio tiene su final
                tbIndex = 0
                for start, stop, table_id in zip(self.start_list, self.stop_list, self.table_id_list):
                    df_by_lines = df_by_lines_ori.copy()
                    match, match2 = None, None
                    start_ori = start
                    # start_name = prepare_name_for_filename(start_ori)
                    start = re.sub(r'\s+', '\s+', start)  # sustituyo espacios por la regex de 1 o mas espacios, para que encuentre las palabra clave "Cuentas a la vista" independientemente de cuantos espacios haya entre sus elementos
                    for index, row in df_by_lines.iterrows():
                        if not match: # hay que comprobar, porque si ya existe match, no quiero que siga buscando por start
                            match = re.search(r'('+start+'){e<=1}', string=row.text, flags=re.IGNORECASE)
                            if match:
                                x, y = row.left, row.top
                        if not match2 and match: # la busqueda de stop puede ser por palabra clave, o si viene vacía buscará dos apariciones seguidas de conf == -1
                            if stop != "":
                                match2 = re.search(r'('+stop+'){e<=1}', string=row.text, flags=re.IGNORECASE)
                            elif stop == "":
                                # encontramos final de tabla mediante 2 conf == -1 seguidos
                                # if ((row.conf <= -1) and (row.next_conf <= -1) and (row.next_conf02 <= -1)) or pd.isna(row.next_conf):  # hay que añadir el isna, porque si la siguiente fila no tiene nada es que es el final de pagina.
                                if ((int(row.conf) <= -1) and (int(row.next_conf) <= -1)) or pd.isna(row.next_conf):
                                    match2 = True
                            if match2:
                                y2 = row.bottom
                                x2 = row.right
                                pc.append((x, y, x2, y2))

                                m = 15 # margin
                                tabla_recortada = img[max(y-m, 0):min(y2+m, img.shape[0]), :]
                                # Image.fromarray(tabla_recortada).show()

                                # from text_localization import text_localization
                                # located_img = text_localization(df_orig, image=img.copy(), min_conf=-1)
                                # Image.fromarray(located_img).show()
                                itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, table_id, section_id, numPag)
                                while itemName[:9] in [item[:9] for item in list(d.keys())]: # comprueba si ya hay un elemento en el diccionario de esta pagina con el mismo numero de orden. Se hacen los slices para comprobar solo la primera parte, ya que luego se agregó mas datos a la nomenclatura
                                    tbIndex += 1
                                    itemName = "{:03d}-table#{}#{}#{}#pag{:02d}.png".format(tbIndex * 2 + 1, banco_name, table_id, section_id, numPag)
                                d[itemName] = tabla_recortada
                                tbIndex += 1

                    match, match2 = None, None
                    # aqui podriamos hacer break para que deje de iterar por el df, pero si queremos que pueda encontrar mas veces la misma tabla, debemos dejar que siga.

            # acaba el bucle de cada start-stop

            # recortamos los segmentos "entre-tablas"
            if not pc:
                im1 = img.copy()
                itemName = "{:03d}.png".format(0)
                d[itemName] = im1
            else:
                for i, (x, y, x2, y2) in enumerate(pc):
                    if y2 - y == 0: # si la primera tabla ocupa cero pasamos. Esto es un error que ha habido que contemplar, no se porque pasa
                        anterior = y2
                        continue
                    if i == 0 and y != 0:  # si es la primera, coge lo que haya por encima, pero si empieza arriba no queremos que intente coger nada por arriba porque habrá errores
                        im1 = img[0:y, :]
                        itemName = "{:03d}.png".format(0)
                        d[itemName] = im1
                        # images.insert(0, im1)
                        # no_tb_imgs_list.append(im1)
                    elif y != 0:  # si es distinta de la primera (y ademas que no este pegada arriba)
                        if y - anterior < 10:  # si la distancia entre el final de una tabla y el inicio de la siguiente es muy pequeño, pasamos a la siguiente.
                            anterior = y2
                        else:
                            im2 = img[anterior:y, :]  # coges lo que hay por encima de la tabla y despues de la anterior tabla
                            itemName = "{:03d}.png".format(i*2)
                            d[itemName] = im2
                            # images.insert(i * 2, im2)
                            # no_tb_imgs_list.append(im2)
                    if i == (len(pc) - 1) and y2 != img.shape[0]:  # si es la ultima tabla, y ademas que quede algo por debajo, es decir que el final sea distinto de la altura total de la imagen
                        im3 = img[y2:, :]  # coges desde el final de la ultima tabla, hasta el final de la pagina
                        itemName = "{:03d}.png".format(len(pc)*2)
                        d[itemName] = im3
                        # images.insert(len(images), im3)
                        # no_tb_imgs_list.append(im3)
                    anterior = y2

            d = dict(sorted(d.items(), key=lambda t: t[0][:3]))
            # guardar en disco
            files = []  # files es cada elemento dentro de una pagina
            filename_sans_extension = os.path.splitext(filename)[0]
            if len(d) >= 1:
                os.remove(path)  # si hay tablas borramos el fichero de la pagina y lo dividimos en trozos
                os.makedirs(os.path.join(directory, filename_sans_extension), exist_ok=True)
                # for i, item in enumerate(no_tb_imgs_list):
                for k, item in d.items():
                    filepath = os.path.join(
                        directory, filename_sans_extension, k
                    )
                    files.append(filepath)
                    cv2.imwrite(filepath, item)
                results.append(files)  # cada elemento de results es una tupla, cuyo primer elemento es el path del fichero, y si hay tablas, el segundo elemento son cada uno de los pngs
            else:
                results.append(path)
            # acaba el bucle de cada pagina

        flat_list_paths = aux.flatten(results)
        for table_filenames in results:
            if not isinstance(table_filenames, (str, bytes)):
                logger.debug("\n".join(table_filenames))
            else:
                logger.debug(table_filenames)
            # paths.append(table_filenames)

        return flat_list_paths, results,
