import re
import cv2
import numpy as np
import pandas as pd
from typing import Tuple, List, Optional
from table_structure_drawer.table_searcher import TableSearcher
from ..detect_non_grided_tables import pre_process_image, find_text_boxes


class TableFixer:

    # TODO: get values from config
    morph_size = (7, 3)
    moprh_transform_iterations = 3

    @staticmethod
    def fix_tables(
            img_df_pairs: List[Tuple[np.array, pd.DataFrame]], table_searcher: TableSearcher,
            margins: Tuple[int, int, int, int], umbral_conf: int = -1, verbose: bool=False
    ) -> List[np.array]:
        imgs, dataframes = [img for img, _ in img_df_pairs], [df for _, df in img_df_pairs]
        text_with_coords = TableFixer.__make_text(dataframes, umbral_conf)
        tables_from_text = table_searcher.search(text_with_coords)
        page_num_and_table_coords_pairs = TableFixer.__find_page_num_and_table_coords_pairs(
            tables_from_text, table_searcher.coords_template
        )
        return TableFixer.__draw_tables(imgs, page_num_and_table_coords_pairs, margins, verbose)

    @staticmethod
    def __draw_tables(
            imgs: List[np.array],
            page_num_and_table_coords_pairs: List[Tuple[int, int, int, int, int]],
            margins: Tuple[int, int, int, int],
            verbose:bool
    ) -> List[np.array]:
        for page_num_and_table_coords in page_num_and_table_coords_pairs:
            page_num, *table_coords = page_num_and_table_coords
            imgs[page_num] = TableFixer.__draw_table(imgs[page_num], table_coords, margins,verbose)
        return imgs


    @staticmethod
    def __draw_table(
            img: np.array, table_coords: Tuple[int, int, int, int], margins: Tuple[int, int, int, int], verbose:bool
    ) -> np.array:
        x0_extended, y0_extended, x1_extended, y1_extended = TableFixer.__extend_coords(img, table_coords, margins)
        # table_img = img[y0_extended: y1_extended, x0_extended: x1_extended]
        pre_processed = pre_process_image(
            img.copy(), morph_size=TableFixer.morph_size, iterations=TableFixer.moprh_transform_iterations
        )  # se dilatan los textos
        pre_processed_table_img = pre_processed[y0_extended: y1_extended, x0_extended: x1_extended]
        text_boxes = find_text_boxes(pre_processed_table_img, min_text_height_limit=20, max_text_height_limit=150, verbose=verbose)  # se buscan los contornos de los textos
        row_sorted_text_boxes = sorted(text_boxes, key=lambda text_box: (text_box[1], text_box[0]))
        col_sorted_text_boxes = sorted(text_boxes, key=lambda text_box: ((text_box[0]), text_box[1]))
        rows = TableFixer.__find_rows(row_sorted_text_boxes)
        cols = TableFixer.__find_cols(col_sorted_text_boxes)
        rows_in_page = [[(x0 + x0_extended, y0 + y0_extended, w, h) for x0, y0, w, h in row] for row in rows]
        cols_in_page = [[(x0 + x0_extended, y0 + y0_extended, w, h) for x0, y0, w, h in col] for col in cols]
        return TableFixer.__draw_table_lines(img, rows_in_page, cols_in_page, border_margin=5)

    @staticmethod
    def __draw_border(
            img: np.ndarray, table_x0: int, table_y0: int, table_x1: int, table_y1: int, border_margin: int,
            color: tuple, thickness: int
    ) -> np.ndarray:
        cv2.line(img,
                 (table_x0 - border_margin, table_y0 - border_margin),
                 (table_x1 + border_margin, table_y0 - border_margin),
                 color,
                 thickness)  # top
        cv2.line(img,
                 (table_x0 - border_margin, table_y1 + border_margin),
                 (table_x1 + border_margin, table_y1 + border_margin),
                 color,
                 thickness)  # bottom
        cv2.line(img,
                 (table_x0 - border_margin, table_y0 - border_margin),
                 (table_x0 - border_margin, table_y1 + border_margin),
                 color,
                 thickness)  # left
        cv2.line(img,
                 (table_x1 + border_margin, table_y0 - border_margin),
                 (table_x1 + border_margin, table_y1 + border_margin),
                 color,
                 thickness)  # right
        return img

    @staticmethod
    def __draw_horizontal_lines(
            img: np.ndarray, rows: List[list], table_x0: int, table_x1: int,
            border_margin: int, color: tuple, thickness: int
    ) -> np.ndarray:
        Ycoords_between_rows = TableFixer.__find_Ycoords_between_rows(rows)
        for line_Ycoord in Ycoords_between_rows:
            p1 = (table_x0 - border_margin, int(line_Ycoord))
            p2 = (table_x1 + border_margin, int(line_Ycoord))
            img = cv2.line(img, p1, p2, color, thickness)
        return img

    @staticmethod
    def __draw_vertical_lines(
            img: np.ndarray, cols: List[list], table_y0: int, table_y1: int,
            border_margin: int, color: tuple, thickness: int
    ) -> np.ndarray:
        Xcoords_between_cols = TableFixer.__find_Xcoords_between_cols(cols)
        for line_Xcoord in Xcoords_between_cols:
            p1 = (int(line_Xcoord), table_y0 - border_margin)
            p2 = (int(line_Xcoord), table_y1 + border_margin)
            img = cv2.line(img, p1, p2, color, thickness)
        return img

    @staticmethod
    def __draw_table_lines(
            img: np.array, rows: List[list], cols: List[list],
            border_margin: int = 5, color: tuple = 0, thickness: int = 4
    ) -> np.ndarray:
        table_x, table_y, table_w, table_h = TableFixer.__get_table_boundaries(rows, cols)
        img = TableFixer.__draw_border(img, table_x, table_y, (table_x + table_w), (table_y + table_h), border_margin, color,
                          thickness)
        img = TableFixer.__draw_horizontal_lines(img, rows, table_x, (table_x + table_w), border_margin, color, thickness)
        img = TableFixer.__draw_vertical_lines(img, cols, table_y, (table_y + table_h), border_margin, color, thickness)
        return img

    @staticmethod
    def __get_table_boundaries(rows: List[list], cols: List[list]):
        upper_text_box = min(rows[0], key=lambda text_box: text_box[1])
        lower_text_box = max(rows[-1], key=lambda text_box: (text_box[1] + text_box[3]))
        most_left_text_box = min(cols[0], key=lambda text_box: text_box[0])
        most_right_text_box = max(cols[-1], key=lambda text_box: (text_box[0] + text_box[2]))
        table_x = most_left_text_box[0]
        table_y = upper_text_box[1]
        table_w = (most_right_text_box[0] + most_right_text_box[2]) - table_x
        table_h = (lower_text_box[1] + lower_text_box[3]) - table_y
        return table_x, table_y, table_w, table_h

    @staticmethod
    def __find_rows(row_sorted_text_boxes: list, y_tolerance: int = 15) -> List[list]:
        idx = 0
        rows = []
        while idx < (len(row_sorted_text_boxes) - 1):
            text_box = row_sorted_text_boxes[idx]
            row = [text_box]
            idx += 1
            while idx < (len(row_sorted_text_boxes)) and abs(row_sorted_text_boxes[idx][1] - text_box[1]) < y_tolerance:
                row.append(row_sorted_text_boxes[idx])
                idx += 1
            rows.append(row)
        return rows

    @staticmethod
    def __find_cols(col_sorted_text_boxes: list) -> List[list]:
        idx = 0
        cols = []
        while idx < (len(col_sorted_text_boxes) - 1):
            text_box = col_sorted_text_boxes[idx]
            col = [text_box]
            idx += 1
            while (idx < len(col_sorted_text_boxes)) \
                    and TableFixer.__are_overlaped_in_Xcoord(col_sorted_text_boxes[idx], text_box):
                col.append(col_sorted_text_boxes[idx])
                idx += 1
            cols.append(col)
        return cols

    @staticmethod
    def __find_Ycoords_between_rows(rows: List[list]) -> list:
        upper_limits_per_row = list(map(lambda row: min(row, key=lambda text_box: text_box[1]), rows))
        lower_limits_per_row = list(map(lambda row: max(row, key=lambda text_box: text_box[1] + text_box[3]), rows))
        limits_between_rows = list(zip(lower_limits_per_row[:-1], upper_limits_per_row[1:]))
        return list(map(lambda t: (t[0][1] + t[0][3] + t[1][1]) / 2, limits_between_rows))

    @staticmethod
    def __find_Xcoords_between_cols(cols: List[list]) -> list:
        left_limits_per_col = list(map(lambda row: min(row, key=lambda text_box: text_box[0]), cols))
        right_limits_per_col = list(map(lambda row: max(row, key=lambda text_box: text_box[0] + text_box[2]), cols))
        limits_between_cols = list(zip(right_limits_per_col[:-1], left_limits_per_col[1:]))
        return list(map(lambda t: (t[0][0] + t[0][2] + t[1][0]) / 2, limits_between_cols))

    @staticmethod
    def __are_overlaped_in_Xcoord(text_box1: tuple, text_box2: tuple) -> bool:
        tb1_x1, tb1_x2 = text_box1[0], text_box1[0] + text_box1[2]
        tb2_x1, tb2_x2 = text_box2[0], text_box2[0] + text_box2[2]
        return (tb1_x1 <= tb2_x1 <= tb1_x2) or (tb1_x1 <= tb2_x2 <= tb1_x2) \
               or (tb2_x1 <= tb1_x1 <= tb2_x2) or (tb2_x1 <= tb1_x2 <= tb2_x2)

    @staticmethod
    def __extend_coords(
            page_img: np.array, table_coords: Tuple[int, int, int, int], margins: Tuple[int, int, int, int]
    ) -> Tuple[int, int, int, int]:
        x0, y0, x1, y1 = table_coords
        margin_left, margin_top, margin_right, margin_bottom = margins
        page_height, page_width = page_img.shape
        x0_extended = max(x0 + margin_left, 0)
        y0_extended = max(y0 + margin_top, 0)
        x1_extended = min(x1 + margin_right, page_width)
        y1_extended = min(y1 + margin_bottom, page_height)
        return (x0_extended, y0_extended, x1_extended, y1_extended)

    @staticmethod
    def __find_page_num_and_table_coords_pairs(
            tables_from_text: List[str], coords_template
    ) -> List[Tuple[int, int, int, int, int]]:
        page_num_and_table_coords_pairs = []
        for table in tables_from_text:
            page_num, x0, y0, x1, y1 = TableFixer.__find_table_coords(table, coords_template)
            page_num_and_table_coords_pairs.append((page_num, x0, y0, x1, y1))
        return page_num_and_table_coords_pairs

    @staticmethod
    def __find_table_coords(table_from_text: str, coords_template) -> Optional[Tuple[int, int, int, int, int]]:
        coords = re.findall(coords_template, table_from_text)
        if not coords:
            return None
        ## getting coords or each word within the table
        table_words_coords = []
        for coord in coords:
            pag_num, x, y, w, h = map(int, re.findall('[0-9]+', coord))
            table_words_coords.append((pag_num, x, y, w, h))
        if not table_words_coords:
            return None
        page_num = table_words_coords[0][0]
        table_x0 = min(map(lambda t: t[1], table_words_coords))
        table_y0 = min(map(lambda t: t[2], table_words_coords))
        table_x1 = max(map(lambda t: t[1] + t[3], table_words_coords))
        table_y1 = max(map(lambda t: t[2] + t[4], table_words_coords))
        return (page_num, table_x0, table_y0, table_x1, table_y1)

    @staticmethod
    def __make_text(dataframes: List[pd.DataFrame], umbral_conf: int) -> str:
        text = ''
        for idx, df in enumerate(dataframes):
            tmp_text = TableFixer.__df_to_text_with_coords(df, umbral_conf, pag_num=idx)
            text = f'{text}\n{tmp_text}'
        return text

    @staticmethod
    def __df_to_text_with_coords(df: pd.DataFrame, umbral_conf: int, pag_num: int) -> str:
        """Mete tantos espacios entre palabras como distancia en coordenadas haya. Creo que es ligeramente más preciso que la versión anterior, pero de momento solo la aplicamos a Sabadell"""
        # umbral_conf = int(umbral_conf)
        # clean up blanks
        mask = (df.conf != '-1') & (df.text != ' ') & (df.text != '')
        df = df.loc[mask, :]
        full_text = ''
        for name, group in df.groupby(['block_num']):
            char_w = sum(group.width) / sum(group.text.str.len())
            prev_par, prev_line, prev_left, yield_ = 0, 0, 0, 0
            text = ''
            for ix, ln in group.iterrows():
                # add new line when necessary
                if prev_par != ln['par_num']:
                    text += '\n'
                    prev_par = ln['par_num']
                    prev_line = ln['line_num']
                    prev_left = 0
                    yield_ = 0
                elif prev_line != ln['line_num']:
                    text += '\n'
                    prev_line = ln['line_num']
                    prev_left = 0
                    yield_ = 0
                added = 0  # num of spaces that should be added
                if ln['left'] > (prev_left):  # Si esta mas a la derecha que el anterior item
                    added_float = (ln['left'] - prev_left + yield_) / char_w
                    added = round(added_float)  # added es cuantos caracteres hay desde el anterior item, asi ponemos tantos espacios como caracteres quepan en ese espacio prev_left) / char_w)  # added es cuantos caracteres hay desde el anterior item, asi ponemos tantos espacios como caracteres quepan en ese espacio
                    if added == 0:
                        added = 1
                    yield_ = added_float - added  # added hay que redondearlo, yield_ es lo que sobra cada vez para ir ajustando en las siguientes palabras, e intentar que salga todo lo más parecido ala página real
                    text += ' ' * (added)
                if ln['conf'] >= umbral_conf:
                    text += f'##pag{pag_num} {ln["left"]} {ln["top"]} {ln["width"]} {ln["height"]}##{ln["text"]}'
                else:
                    text += ' ' * (len(ln['text']) + 1)
                prev_left = ln['left'] + ln['width']
            text += '\n'
            full_text = f'{full_text}\n{text}'
        return full_text
