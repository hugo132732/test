import os
import cv2
import numpy as np
from PIL import Image
from ocr_tables import borrar_cuadricula

# This only works if there's only one table on a page
# Important parameters:
#  - morph_size
#  - min_text_height_limit
#  - max_text_height_limit
#  - cell_threshold
#  - min_columns


def show_contours(image, contours, approx_polys=False, verbose=True):
    img1 = cv2.cvtColor(image,
                        cv2.COLOR_GRAY2RGB)  # pintaremos sobre una imagen con 3 canales, porque sino se vera blanco, en lugar de rojo
    ori = img1.copy()
    for contour in contours:
        if approx_polys:
            # entrará por aqui si es un aproxPolys
            cv2.drawContours(img1, [contour], -1, (255, 0, 0), 3)
        elif type(contour).__module__ == np.__name__:
        # if isinstance(contour, list):
            # si es un contour normal entra por aqui, no se si el hecho de que sea un contour normal se comprueba siendo un numpy o una lista
            cv2.drawContours(img1, contour, -1, (255, 0, 0), 3)
        elif len(contour) == 4 and isinstance(contour, tuple):
            # si son boundingRect debe entrar por aqui, por semantica, vamos a denominarlo rect
            rect = contour
            x, y, w, h = rect
            cv2.rectangle(img1, (x, y), (x + w, y + h), (255, 0, 0), 2)
    if verbose:
        # Stack the two images side by side, then show the image after:
        out = np.hstack([ori, img1])
        # Now show the image
        Image.fromarray(out).show()

    if not verbose:
        return img1

def pre_process_image(img, save_in_file=None, morph_size=(8, 8), iterations=4):
    # # get rid of the color
    # pre = borrar_cuadricula(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), 0.8, 0.02)
    # Otsu threshold
    pre = cv2.threshold(img, 250, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    # dilate the text to make it solid spot
    cpy = pre.copy()
    struct = cv2.getStructuringElement(cv2.MORPH_RECT, morph_size)
    cpy = cv2.morphologyEx(~cpy, cv2.MORPH_CLOSE, struct, anchor=(-1, -1), iterations=iterations)
    pre = ~cpy
    # Image.fromarray(pre).show()

    if save_in_file is not None:
        cv2.imwrite(save_in_file, pre)
    return pre


def find_text_boxes(pre, min_text_height_limit=6, max_text_height_limit=80, verbose=False):
    # Looking for the text spots contours
    # OpenCV 3
    # img, contours, hierarchy = cv2.findContours(pre, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    # OpenCV 4
    # BLUR_KERNEL_SIZE = (17, 17)
    # STD_DEV_X_DIRECTION = 0
    # STD_DEV_Y_DIRECTION = 0
    # blurred = cv2.GaussianBlur(pre, BLUR_KERNEL_SIZE, STD_DEV_X_DIRECTION, STD_DEV_Y_DIRECTION)
    # struct = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1))
    # dilated = cv2.dilate(pre, struct, iterations=1)
    contours, hierarchy = cv2.findContours(pre, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)


    # Getting the texts bounding boxes based on the text size assumptions
    boxes = []
    for contour in contours:
        box = cv2.boundingRect(contour)
        h = box[3]

        if min_text_height_limit < h < max_text_height_limit:
            boxes.append(box)
    if verbose:
        show_contours(pre, boxes)
    return boxes


def find_table_in_boxes(pre_processed, boxes, row_threshold=25, col_threshold=200, min_columns=3):
    rows = {}
    cols = {}

    # cols_ix = []
    # row_ix = []
    # for box in boxes:
    #     (x, y, w, h) = box
    #     col_key = x // col_threshold
    #     row_key = y // row_threshold
    #     cols_ix.append(col_key)
    #     row_ix.append(row_key)
    # df = pd.DataFrame(index=row_ix, columns=cols_ix)

    # Clustering the bounding boxes by their positions
    for box in boxes:
        (x, y, w, h) = box
        col_key = x // col_threshold
        row_key = y // row_threshold
        cols[col_key] = [box] if col_key not in cols else cols[col_key] + [box] # va metiendo listas con las coordenadas en cada elemento del diccionario
        rows[row_key] = [box] if row_key not in rows else rows[row_key] + [box]

    # Filtering out the clusters having less than x cols
    # cols02 = {k: v for k, v in cols.items() if len(v) >= min_columns} # las columnas no podemos filtrarlas porque hay muchos casos que solo tienen un elemento
    rows02 = {k: v for k, v in rows.items() if len(v) >= min_columns}
    # table_cells = list(filter(lambda r: len(r) >= min_columns, rows.values()))

    # Sorting the row cells by x coord
    rows03 = {k: v for k, v in sorted(rows02.items(), key=lambda item: item[0])}
    cols03 = {k: v for k, v in sorted(cols.items(), key=lambda item: item[1])}

    # table_cells = [list(sorted(tb)) for tb in table_cells]
    # Sorting rows by the y coord
    # table_cells = list(sorted(table_cells, key=lambda r: r[0][1]))

    # para ver qué va quedando despues de filtrar
    show_contours(pre_processed, [item for sublist in rows03.values() for item in sublist])

    cols_x_coords = [min(v[0]) for k, v in cols03.items()]
    lastkey = list(cols03)[-1]
    last_coord = max([v[0] for v in cols03[lastkey]])
    cols_x_coords.append(last_coord)

    return rows03, cols03


def build_lines(table_cells):
    if table_cells is None or len(table_cells) <= 0:
        return [], []

    max_last_col_width_row = max(table_cells, key=lambda b: b[-1][2]) # se queda con la fila, cuya ultima columna tenga mayor ancho
    max_x = max_last_col_width_row[-1][0] + max_last_col_width_row[-1][2] # coordenada en x de la ultima celda de la fila seleccionada anteriormente

    max_last_row_height_box = max(table_cells[-1], key=lambda b: b[3])
    max_y = max_last_row_height_box[1] + max_last_row_height_box[3]

    hor_lines = []
    ver_lines = []

    for box in table_cells: # box es una fila con tantas celdas como tenga
        x = box[0][0]
        y = box[0][1] # porque se queda con la primera y, en lugar de con la media de las alturas?
        hor_lines.append((x, y, max_x, y)) # esto es para pintar las lineas luego, que se pasan 2 pares de coordenadas

        y_min = min([b[1] for b in table_cells[0]])
        y_max = max([b[1] for b in table_cells[0]])
    for line in table_cells: # aqui hay que recurrir al diccionario de columnas
        x = [b[0] for b in line]
        ver_lines.append((x, y_min, x, y_max))

    (x, y, w, h) = table_cells[0][-1]
    ver_lines.append((max_x, y, max_x, max_y))
    (x, y, w, h) = table_cells[0][0]
    hor_lines.append((x, max_y, max_x, max_y))

    return hor_lines, ver_lines


if __name__ == "__main__":
    path = r'.\transformed_pngs\CCELETTER0202679_BBVA'  # esta tiene lineas inconsistentes, asi que hacer un multiply es lo mejor que tenemos
    # path = r'.\transformed_pngs\CCELETTER0250419_BSCH'  # esta está con lineas borradas
    filename = 'CCELETTER0202679_BBVA_transformed_pag02.png'
    # filename = 'CCELETTER0250419_BSCH_transformed_pag04.png'
    in_file = os.path.join(path, filename)
    pre_file = os.path.join(path, "pre.png")
    out_file = os.path.join(path, "out.png")

    img = cv2.imread(os.path.join(in_file))

    pre_processed = pre_process_image(img, pre_file, morph_size=(9, 3)) # se dilatan los textos
    text_boxes = find_text_boxes(pre_processed, min_text_height_limit=20, max_text_height_limit=150) # se buscan los contornos de los textos
    cells = find_table_in_boxes(text_boxes)
    hor_lines, ver_lines = build_lines(cells)

    # Visualize the result
    vis = img.copy()

    # for box in text_boxes:
    #     (x, y, w, h) = box
    #     cv2.rectangle(vis, (x, y), (x + w - 2, y + h - 2), (0, 255, 0), 1)

    for line in hor_lines:
        [x1, y1, x2, y2] = line
        cv2.line(vis, (x1, y1), (x2, y2), (0, 0, 255), 4)

    for line in ver_lines:
        [x1, y1, x2, y2] = line
        cv2.line(vis, (x1, y1), (x2, y2), (0, 0, 255), 4)

    cv2.imwrite(out_file, vis)

