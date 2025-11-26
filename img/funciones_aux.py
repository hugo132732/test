import cv2
import numpy as np
from PIL import Image
import math
import pytesseract
# from collections.abc import Iterable
import collections
import os
import shutil
import re
import math
import logging
import pandas as pd
from deskew import deskew
from typing import Optional



def get_contours(input_img, banco, retrieval_mode, anchura_tablas=0.9, altura_tablas=0.9, gc_sfm=-2, verbose=False, alargar_horizontales_hasta=3000, alargar_verticales_hasta=200, dilate_iterations=1, borrar_cuadricula=False, caso_de_uso="", dp={}):
    BLUR_KERNEL_SIZE = (17, 17)
    STD_DEV_X_DIRECTION = 0
    STD_DEV_Y_DIRECTION = 0
    blurred = cv2.GaussianBlur(input_img, BLUR_KERNEL_SIZE, STD_DEV_X_DIRECTION, STD_DEV_Y_DIRECTION)
    MAX_COLOR_VAL = 255
    BLOCK_SIZE = 15
    SUBTRACT_FROM_MEAN = gc_sfm

    # closing_kernel_size = np.ones((5, 5), np.uint8)
    # closing = cv2.morphologyEx(blurred, cv2.MORPH_CLOSE, closing_kernel_size) # esto era para intentar quitar el ruido externo, pero no hace na

    img_bin = cv2.adaptiveThreshold(
        ~blurred,
        MAX_COLOR_VAL,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        BLOCK_SIZE,
        SUBTRACT_FROM_MEAN,
    )
    img_bin, debug_img_rgb = deskew(img_bin, verbose=verbose)
    if caso_de_uso == "celdas":
        img_bin = cv2.copyMakeBorder(
            img_bin,
            top=3,
            bottom=3,
            left=3,
            right=3,
            borderType=cv2.BORDER_CONSTANT,
            value=[255, 255, 255]
        )
    image_height, image_width = img_bin.shape
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(image_width * anchura_tablas / 4), 1))  # dividido 4 es para que busque lineas mas cortas y no haya problemas con los escalones del escaneado
    if caso_de_uso == "buscar_tablas":
        h_closing_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 1))
        h_closing = cv2.morphologyEx(img_bin, cv2.MORPH_CLOSE, h_closing_kernel, iterations=2)
    elif caso_de_uso == "celdas":
        h_closing_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (10, 1))
        h_closing = cv2.morphologyEx(img_bin, cv2.MORPH_CLOSE, h_closing_kernel, iterations=2)
    horizontally_opened = cv2.morphologyEx(h_closing, cv2.MORPH_OPEN, horizontal_kernel)  # intuitivamente parece que busca repeticiones del elemento horizontal_kernel, segun la teoria es erosion followed by dilation
    horizontally_dilated = cv2.dilate(horizontally_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (int(alargar_horizontales_hasta), 1)), iterations=1)

    if caso_de_uso == "borrar_dashed_horizontal":
        return horizontally_dilated
    valor_altura_tablas = int((altura_tablas * (dp["dpi"] / 400)) if altura_tablas > 1 else (image_height * altura_tablas))
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, valor_altura_tablas))
    if caso_de_uso == "buscar_tablas":
        v_closing_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 10))
        v_closing = cv2.morphologyEx(img_bin, cv2.MORPH_CLOSE, v_closing_kernel, iterations=1)
    elif caso_de_uso == "celdas":
        v_closing = img_bin
    vertically_opened = cv2.morphologyEx(v_closing, cv2.MORPH_OPEN, vertical_kernel)
    vertically_dilated = cv2.dilate(vertically_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(alargar_verticales_hasta))), iterations=dilate_iterations)

    mask = horizontally_dilated + vertically_dilated
    if caso_de_uso == "celdas":
        mask = cv2.ximgproc.thinning(mask)
        mask = cv2.dilate(mask, np.ones((12, 12), np.uint8), iterations=1)
    contours, heirarchy = cv2.findContours(mask, getattr(cv2, retrieval_mode), cv2.CHAIN_APPROX_NONE)
    if verbose:
        show_contours(input_img, contours)

    return contours


def remove_table_sides(input_img, gc_sfm=-2, verbose=False,  alargar_verticales_hasta=2000, dilate_iterations=1):
    BLUR_KERNEL_SIZE = (17, 17)
    STD_DEV_X_DIRECTION = 0
    STD_DEV_Y_DIRECTION = 0
    blurred = cv2.GaussianBlur(input_img, BLUR_KERNEL_SIZE, STD_DEV_X_DIRECTION, STD_DEV_Y_DIRECTION)
    MAX_COLOR_VAL = 255
    BLOCK_SIZE = 15
    SUBTRACT_FROM_MEAN = gc_sfm

    # closing_kernel_size = np.ones((5, 5), np.uint8)
    # closing = cv2.morphologyEx(blurred, cv2.MORPH_CLOSE, closing_kernel_size) # esto era para intentar quitar el ruido externo, pero no hace na

    img_bin = cv2.adaptiveThreshold(
        ~blurred,
        MAX_COLOR_VAL,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        BLOCK_SIZE,
        SUBTRACT_FROM_MEAN,
    )
    image_height, image_width = img_bin.shape

    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(image_height*0.05)))
    vertically_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)
    vertically_dilated = cv2.dilate(vertically_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(alargar_verticales_hasta))), iterations=dilate_iterations)

    contours, heirarchy = cv2.findContours(vertically_dilated, getattr(cv2, "RETR_EXTERNAL"), cv2.CHAIN_APPROX_SIMPLE)
    if verbose:
        show_contours(input_img, contours)
    x_list = [x[0][0] for c in contours for x in c]
    minimo = max(min(x_list)-10, 0)
    maximo = min(max(x_list)+10, image_width)

    image = input_img[:, minimo:maximo]
    if verbose:
        Image.fromarray(image).show()
    return image


def comprobar_orden_celdas(image, rows):
    img1 = image.copy()
    img1 = cv2.cvtColor(img1, cv2.COLOR_GRAY2RGB)
    FONT_SCALE = 1.6
    FONT_COLOR = (0, 255, 0)
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            x, y, w, h = cell
            cv2.putText(
                img1,
                "{},{}".format(i, j),
                (int(x + w - w / 2), int(y + h - h / 2)),
                cv2.FONT_HERSHEY_SIMPLEX,
                FONT_SCALE,
                FONT_COLOR,
                2,
            )
    Image.fromarray(img1).show()


def find_tables(image, banco, anchura_tablas, altura_tablas, gc_sfm=-2, avh=200, verbose=False):
    if len(image.shape) == 3:
        imgray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        imgray = image

    contours = get_contours(imgray, banco, retrieval_mode= "RETR_EXTERNAL", anchura_tablas=anchura_tablas, altura_tablas=altura_tablas, gc_sfm=gc_sfm, verbose=verbose, alargar_verticales_hasta=avh, caso_de_uso="buscar_tablas")

    MIN_TABLE_AREA = 1e5
    contours = [c for c in contours if cv2.contourArea(c) > MIN_TABLE_AREA]
    contours = [c for c in contours if cv2.boundingRect(c)[2] > imgray.shape[1]*0.35] # exige que el ancho de la tabla detectada sea al menos el 35% del ancho completo de la imagen, para evitar coger logos por ejemplo

    perimeter_lengths = [cv2.arcLength(c, True) for c in contours]
    epsilons = [0.02 * p for p in perimeter_lengths]
    approx_polys = [cv2.approxPolyDP(c, e, True) for c, e in zip(contours, epsilons)] # coge los contornos y los aproxima a un poligono cerradp
    if verbose:
        show_contours(image, approx_polys, approx_polys=True)
    bounding_rects = [cv2.boundingRect(a) for a in approx_polys] # convierte el poligono cerrado en un rectangulo
    if verbose:
        show_contours(image, bounding_rects)
    # The link where a lot of this code was borrowed from recommends an
    # additional step to check the number of "joints" inside this bounding rectangle.
    # A table should have a lot of intersections. We might have a rectangular image
    # here though which would only have 4 intersections, 1 at each corner.
    # Leaving that step as a future TODO if it is ever necessary.
    bounding_rects = sorted(bounding_rects, key=lambda x: x[1]) # ordenamos segun el elemento 1, que es la y, para que la primera tabla sea la que esta mas arriba
    bounding_rects = [b for b in bounding_rects if b[3] > 50] # si no tiene un minimo de altura, a tomar por culo la tabla
    images = [image[y:y + h, x:x + w] for x, y, w, h in bounding_rects]

    # images2 = []
    # images2[0] = remove_table_sides(images[0])
    images = [remove_table_sides(i) for i in images]

    image_sin_tablas = image.copy()
    images_sin_tablas = []
    for i, (x, y, w, h) in enumerate(bounding_rects):
        if h == 0:
            anterior = y + h
            continue
        if i == 0 and y != 0:  # si es la primera, coge lo que haya por encima, pero si empieza arriba no queremos que intente coger nada por arriba porque habrá errores
            im1 = image[0:0 + y, :]
            images.insert(0, im1)
            images_sin_tablas.append(im1)
        elif y != 0: # si es distinta de la primera (y ademas que no este pegada arriba)
            im2 = image[anterior:y, :]  # coges lo que hay por encima de la tabla y despues de la anterior tabla
            images.insert(i*2,im2)
            images_sin_tablas.append(im2)
        if i == len(bounding_rects)-1 and (y+h) != image.shape[0]: # si es la ultima tabla, y ademas que quede algo por debajo, es decir que el final sea distinto de la altura total de la imagen
            im3 = image[y+h:,:]  # coges desde el final de la ultima tabla, hasta el final de la pagina
            images.insert(len(images), im3)
            images_sin_tablas.append(im3)
        anterior = y + h
        # image_sin_tablas[y:y + h, x:x + w] = stats.mode(image, axis=None)[0] # lo que extraemos lo ponemos en blanco (mas concretamente le daremos el valor mas repetido en la image) para que no se vuelva a leer

    return images, images_sin_tablas


def extract_cell_images_from_table(image, log_directory, banco, anchura_tablas, altura_tablas, dp, gc_sfm=-2, avh_dc=1, verbose=False):
    if len(image.shape) == 3:
        imgray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        imgray = image
    contours = get_contours(imgray, banco=banco, retrieval_mode="RETR_TREE", anchura_tablas=anchura_tablas, altura_tablas=altura_tablas, gc_sfm=gc_sfm,  verbose=verbose, alargar_horizontales_hasta=3000, alargar_verticales_hasta=3000, dilate_iterations=20, caso_de_uso="celdas", dp=dp)

    perimeter_lengths = [cv2.arcLength(c, True) for c in contours]
    epsilons = [0.01 * p for p in perimeter_lengths]
    approx_polys = [cv2.approxPolyDP(c, e, True) for c, e in zip(contours,
                                                                 epsilons)]  # aproxima al poligono mas parecido a partir de un contorno, epsilons es el nivel de accuracy que le pides https://docs.opencv.org/master/dd/d49/tutorial_py_contour_features.html

    img_log = show_contours(image, approx_polys, approx_polys=True, verbose=verbose)
    dir = os.path.split(log_directory)[0]
    new_path = log_directory
    if bool(re.search("transformed_pag01\\\\00[10]-table$", new_path)) and os.path.exists(dir) and os.path.isdir(dir):
        shutil.rmtree(dir)
    os.makedirs(dir, exist_ok=True)
    cv2.imwrite(new_path + ".png", img_log)

    # Filter out contours that aren't rectangular. Those that aren't rectangular
    # are probably noise.
    approx_rects = [p for p in approx_polys if len(p) == 4]
    bounding_rects = [cv2.boundingRect(a) for a in approx_rects]

    # Filter out rectangles that are too narrow or too short.
    MIN_RECT_WIDTH = 40
    MIN_RECT_HEIGHT = 10
    bounding_rects = [
        r for r in bounding_rects if MIN_RECT_WIDTH < r[2] and MIN_RECT_HEIGHT < r[3]
    ]



    if len(bounding_rects) == 0:
        return [[image]]
        """si no hay bounding rects es porque ncuentra una tabla, pero no tiene celdas dentro, y ademas al haberla recortado muy justa antes all detectar tabla
        hace que ahora no encuentre ni un rectangulo. Así que devolvemos la imagen con el formato de lista dentro de lista, que es como se devolveria 
        una tabla con una sola celda"""

    # The largest bounding rectangle is assumed to be the entire table.
    # Remove it from the list. We don't want to accidentally try to OCR
    # the entire table.
    largest_rect = max(bounding_rects, key=lambda r: r[2] * r[3])
    bounding_rects = [b for b in bounding_rects if b is not largest_rect]

    cells=[]
    for x, y, w, h in bounding_rects: # Eliminamos los contornos de celda que contengan celdas con poca informacion, desviacion tipica menor 15, lo que estamos haciendo es quitar algunas celdas que seguro que estan vacias
        # if np.std(image[y:y + h, x:x + w]) > 5:
        cells.append((x, y, w, h))

    # cells = [c for c in bounding_rects]

    def cell_in_same_row(c1, c2):  # comprueba si dos celdas estan en la misma fila y devuelve True en caso afirmativo
        c1_center = c1[1] + c1[3] - c1[3] / 2
        c2_bottom = c2[1] + c2[3]
        c2_top = c2[1]
        return c2_top < c1_center < c2_bottom

    orig_cells = [c for c in cells]
    rows = []
    while cells:
        first = cells[0]
        rest = cells[1:]
        cells_in_same_row = sorted(
            [
                c for c in rest
                if cell_in_same_row(c, first)
            ],
            key=lambda c: c[0]
        )

        row_cells = sorted([first] + cells_in_same_row, key=lambda c: c[0])
        rows.append(row_cells)
        cells = [
            c for c in rest
            if not cell_in_same_row(c, first)
        ]

    # Sort rows by average height of their center.
    def avg_height_of_center(row):
        centers = [y + h - h / 2 for x, y, w, h in row]
        return sum(centers) / len(centers)

    rows.sort(key=avg_height_of_center)

    if verbose:
        comprobar_orden_celdas(image, rows)

    cell_images_rows = []
    for row in rows:
        cell_images_row = []
        for x, y, w, h in row:
            cell_images_row.append(image[y:y + h, x:x + w])
        cell_images_rows.append(cell_images_row)
    return cell_images_rows # es una lista de listas, el primer hijo es cada fila, y el nieto contiene las celdas de cada fila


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

def crop_to_text(image, banco, verbose=True):
    if len(image.shape) == 3:
        imgray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        imgray = image
    MAX_COLOR_VAL = 255
    BLOCK_SIZE = 15
    SUBTRACT_FROM_MEAN = -2

    # if banco == "bbva":
    img_bin = cv2.threshold(imgray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    # else:
    #     img_bin = cv2.adaptiveThreshold(
    #         ~imgray,
    #         MAX_COLOR_VAL,
    #         cv2.ADAPTIVE_THRESH_MEAN_C,
    #         cv2.THRESH_BINARY,
    #         BLOCK_SIZE,
    #         SUBTRACT_FROM_MEAN,
    #     )

    #img_bin tiene que se background oscuro
    img_h, img_w = img_bin.shape
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(img_w * 0.5), 1))
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(img_h * 0.7)))
    horizontal_lines = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, horizontal_kernel)
    vertical_lines = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)
    both = horizontal_lines + vertical_lines
    cleaned = img_bin - both

    # Get rid of little noise.
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    opened = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel) # erode and dilate, y asi los puntos mas peques desaparecen
    opened = cv2.dilate(opened, kernel)

    contours, hierarchy = cv2.findContours(opened, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if verbose:
        show_contours(image, contours)
    bounding_rects = [cv2.boundingRect(c) for c in contours]
    if verbose:
        show_contours(image, bounding_rects)
    NUM_PX_COMMA = 8
    MIN_CHAR_AREA = 5 * 9
    char_sized_bounding_rects = [(x, y, w, h) for x, y, w, h in bounding_rects if w * h > MIN_CHAR_AREA and w > 4 and h > 7 and x > 1 and y > 1 and ((x+w) < (image.shape[1]-1) or (y+h) < (image.shape[0]-1))]
    if char_sized_bounding_rects:
        if verbose:
            show_contours(image, char_sized_bounding_rects)
        minx, miny, maxx, maxy = math.inf, math.inf, 0, 0
        for x, y, w, h in char_sized_bounding_rects: # coge los limites del conjunto de contornos, para asi recortar posteriormente
            minx = min(minx, x)
            miny = min(miny, y)
            maxx = max(maxx, x + w)
            maxy = max(maxy, y + h)
        x, y, w, h = minx, miny, maxx - minx, maxy - miny
        cropped = image[max(0,y-NUM_PX_COMMA):min(img_h, y + h + NUM_PX_COMMA), max(0,x-NUM_PX_COMMA):min(img_w, x + w + NUM_PX_COMMA)]
        if verbose:
            Image.fromarray(cropped).show()
    else:
        # If we morphed out all of the text, assume an empty image.
        cropped = MAX_COLOR_VAL * np.ones(shape=(20, 100), dtype=np.uint8)
    # bordered = cv2.copyMakeBorder(cropped, 5, 5, 5, 5, cv2.BORDER_REPLICATE, None, 255)
    return cropped


def ocr_image(image, banco=None, lang="", config='--psm 4 -c preserve_interword_spaces=1', df_conf=""):
    if banco:
        if banco == "bankia":
            lang = "eng+spa"
        elif banco == "la_caixa|caixabank":
            lang = "spa+cat"
        else:
            lang = 'eng+spa'

    if lang == "":
        string = pytesseract.image_to_string(image, config=config)
        data = pytesseract.image_to_data(image,
                                             config=config,
                                             output_type=pytesseract.Output.DICT)
        tess_df = pd.DataFrame(data)
        df_conf = df_conf.append(tess_df)

    else:
        string = pytesseract.image_to_string(image, lang, config=config)
        data = pytesseract.image_to_data(image,
                                             lang=lang,
                                             config=config,
                                             output_type=pytesseract.Output.DICT)
        tess_df = pd.DataFrame(data)
        df_conf = df_conf.append(tess_df)
    return string, df_conf

# def flatten_old(l):
#     for el in l:
#         if isinstance(el, Iterable) and not isinstance(el, (str, bytes)):
#             yield from flatten(el)
#         else:
#             yield el


def flatten(x):
    if isinstance(x, collections.Iterable) and not isinstance(x, (str, bytes)):
        return [a for i in x for a in flatten(i)]
    else:
        return [x]

def pintar_mascara_con_color_fondo(img, mask):
    color_fondo = np.amax(img)
    negro = np.amin(img)
    inv = color_fondo - negro
    dif = 255 - inv
    dif_img = cv2.subtract(mask, np.array([dif]).__int__())
    output = cv2.add(img, dif_img)
    result = np.clip(output, negro, color_fondo)
    return result


def enderezar(imagen):
    binaria = cv2.Canny(imagen, 50, 150, apertureSize=3)
    # Usar la transformada de Hough para encontrar líneas
    # en la imagen binarizada, con una resolución de medio
    # grado (pi/720) y quedándose sólo con las líneas que
    # alcancen puntuación de 720 o más (que serán las
    # más largas)
    lineas = cv2.HoughLines(binaria, 1, np.pi / 720, 200)

    # Recopilemos qué ángulos ha encontrado la transformada
    # de hough para cada una de las líneas halladas
    angulos = []
    for linea in lineas:

        rho, theta = linea[0]
        # print('theta: ', theta, rho)
        if rho < 0:
            theta = -theta

        # Quedarse solo con las rayas próximas a la horizontal
        # (con un error de +-10 grados)
        if not estan_cercanos(theta, np.pi / 2, np.deg2rad(10)):
            continue;

        angulos.append(theta)

    # Ahora contemos cuántas veces aparece cada ángulo
    from collections import Counter
    veces = Counter(angulos)

    # Quedémonos con los tres casos más frecuentes
    frecuentes = veces.most_common(3)

    # Y calculemos el promedio de esos tres casos
    suma = sum(angulo * repeticion for angulo, repeticion in frecuentes)
    repeticiones = sum(repeticion for angulo, repeticion in frecuentes)
    angulo = suma / repeticiones

    angulo = np.rad2deg(angulo - np.pi / 2)
    # print("[INFO] angulo: {​​​​:.5f}​​​​".format(angulo))

    # Ahora enderecemos la imagen, girando el ángulo detectado
    if angulo > 0:
        (h, w) = imagen.shape[:2]
        centro = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(centro, angulo, 1.0)
        girada = cv2.warpAffine(imagen, M, (w, h),
                                flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        imagen = girada
    # Y volcamos a disco el resultado
    # cv2.imwrite(salida, girada)
    return (imagen)

def estan_cercanos(a1, a2, error):
    cases = np.unwrap([a2-error, a1, a2 + error])
    return cases[0] <= cases[1] <= cases[2]

def df_to_text(df, umbral_conf):  # code from https://stackoverflow.com/a/59666326
    umbral_conf = int(umbral_conf)
    xlsx_path = make_available_path(folder=r'excels', name='c', extension='xlsx')
    df.to_excel(xlsx_path)
    # clean up blanks
    df1 = df[(df.conf != '-1') & (df.text != ' ') & (df.text != '')]
    # sort blocks vertically
    sorted_blocks = df1.groupby('block_num').first().sort_values('top').index.tolist()
    full_text = ''
    for block in sorted_blocks:
        curr = df1[df1['block_num'] == block]
        sel = curr
        # sel = curr[curr.text.str.len() > 3]
        # sel = curr.loc[((curr.text.str.len() * curr.conf) >= (umbral_conf*4)) | (curr.conf >= umbral_conf)]
        char_w = max((sel.width / sel.text.str.len()).mean() , 1) # el ancho de cada palabra entre el numero de letras de cada una de ellas. Luego la media y asi sabemos el ancho medio de cada letra
        prev_par, prev_line, prev_left = 0, 0, 0
        text = ''
        for ix, ln in sel.iterrows():
            # add new line when necessary
            if prev_par != ln['par_num']:
                text += '\n'
                prev_par = ln['par_num']
                prev_line = ln['line_num']
                prev_left = 0
            elif prev_line != ln['line_num']:
                text += '\n'
                prev_line = ln['line_num']
                prev_left = 0

            added = 0  # num of spaces that should be added
            if (ln['left'] / char_w) > (prev_left + 1):
                added = int((ln['left']) / char_w) - prev_left
                text += ' ' * added
            # if (ln['conf'] >= umbral_conf) | ((ln['conf'] * len(ln['text'])) >= (umbral_conf * 4)):
            if ln['conf'] >= umbral_conf:
                text += ln['text'] + ' '
            else:
                text += ' ' * (len(ln['text']) + 1)
            prev_left += len(ln['text']) + added + 1
        text += '\n'
        full_text = f'{full_text}\n{text}'
    return full_text

def df_to_text_02(df, umbral_conf,pdf_name, index):  # code from https://stackoverflow.com/a/59666326
    """Mete tantos espacios entre palabras como distancia en coordenadas haya. Creo que es ligeramente más preciso que la versión anterior, pero de momento solo la aplicamos a Sabadell"""
    umbral_conf = int(umbral_conf)
    # xlsx_path = make_available_path(folder=r'excels', name="_".join([pdf_name, str(index)]), extension='xlsx')
    # df.to_excel(xlsx_path)
    # clean up blanks
    mask = (df.conf != '-1') & (df.text != ' ') & (df.text != '')
    df = df.loc[mask, :]
    # sort blocks vertically
    # sorted_lines = df1.groupby(['block_num', 'par_num', 'line_num']).first().sort_values('top').index.tolist()
    # char_w = sum(df.width) / sum(df.text.str.len())
    full_text = ''
    for name, group in df.groupby(['block_num']):
        char_w = sum(group.width) / sum(group.text.str.len())
        # char_w = max((sel.width / sel.text.str.len()).mean() , 1)  # el ancho de cada palabra entre el numero de letras de cada una de ellas. Luego la media y asi sabemos el ancho medio de cada letra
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
                added = round(added_float) # added es cuantos caracteres hay desde el anterior item, asi ponemos tantos espacios como caracteres quepan en ese espacio prev_left) / char_w)  # added es cuantos caracteres hay desde el anterior item, asi ponemos tantos espacios como caracteres quepan en ese espacio
                if added == 0:
                    added = 1
                yield_ = added_float - added  # added hay que redondearlo, yield_ es lo que sobra cada vez para ir ajustando en las siguientes palabras, e intentar que salga todo lo más parecido ala página real
                text += ' ' * (added)
            if ln['conf'] >= umbral_conf:
                text += ln['text']
            else:
                text += ' ' * (len(ln['text']) + 1)
            prev_left = ln['left'] + ln['width']
        text += '\n'
        full_text = f'{full_text}\n{text}'
    return full_text

def df_to_text_03(df, umbral_conf, pdf_name, index):  # code from https://stackoverflow.com/a/59666326
    """Mete tantos espacios entre palabras como distancia en coordenadas haya. Creo que es ligeramente más preciso que la versión anterior, pero de momento solo la aplicamos a Sabadell"""
    umbral_conf = int(umbral_conf)
    xlsx_path = make_available_path(folder=r'excels', name="_".join([pdf_name, str(index)]), extension='xlsx')
    df.to_excel(xlsx_path)
    # clean up blanks
    mask = (df.conf != '-1') & (df.text != ' ') & (df.text != '')
    df = df.loc[mask,:]
    maxWidth = df[['left', 'width']].sum(1).max()
    # sort blocks vertically
    sorted_blocks = df.groupby('block_num').first().sort_values('top').index.tolist()
    i = df['line_num']
    df['rowid'] = i.ne(i.shift()).cumsum()  # incremental id each time line_num changes
    full_text = ''
    for block in sorted_blocks:
        sel = df[df['block_num'] == block]
        char_w = sum(sel.width) / sum(sel.text.str.len())
        prev_par, prev_line, prev_left = 0, 0, 0
        text = ' '* (maxWidth + 500)
        for ix, ln in sel.iterrows():
            # add new line when necessary
            if prev_par != ln['par_num']:
                text += '\n'
                prev_par = ln['par_num']
                prev_line = ln['line_num']
                prev_left = 0
            elif prev_line != ln['line_num']:
                text += '\n'
                prev_line = ln['line_num']
                prev_left = 0

            offset = ln['left'] - prev_left
            if ln['conf'] >= umbral_conf:
                text = text + " "*offset + ln['text']
            # https://stackoverflow.com/questions/54860229/python-print-at-a-given-position-from-the-left-of-the-screen/54862369

            prev_left = ln['left'] + ln['width']
        text += '\n'
        full_text = f'{full_text}\n{text}'
    return full_text

def make_available_path(folder, name="", extension="xlsx"):
    count = 1
    while os.path.exists(os.path.join(folder, f'{name}{count}.{extension}')):
        count += 1
    if count == 1:
        return os.path.join(folder, f'{name}.{extension}')
    else:
        return os.path.join(folder, f'{name}{count}.{extension}')

def borrar_contenido_carpeta(folder, extension):
    for filename in [f for f in os.listdir(folder) if f.endswith(extension)]:
        file_path = os.path.join(folder, filename)
        try:
            if os.path.isfile(file_path) or os.path.islink(file_path):
                os.unlink(file_path)
            elif os.path.isdir(file_path):
                shutil.rmtree(file_path)
        except Exception as e:
            print('Failed to delete %s. Reason: %s' % (file_path, e))
            pass

def borrar_elementos_creados():
    borrar_contenido_carpeta('./excels/', '.xlsx')
    borrar_contenido_carpeta('./imgs/', '.png')
    shutil.rmtree('./transformed_pngs/', ignore_errors=True, onerror=None)
    shutil.rmtree('./log_tablas/', ignore_errors=True, onerror=None)


def borrar_transformed_pngs_de_esta_carta(path):
    """Antes de empezar a meter pngs es mejor borrar por si se ha hecho una ejecucion anterior sobre la misma carta y se ha cambiaod algo
    No afecta en produccion pero al tocar parámetros es más seguro hacerlo así"""
    filename = os.path.split(path)[-1]
    filename_sans_extension = os.path.splitext(filename)[0]
    folder = os.path.join('./transformed_pngs/',filename_sans_extension)
    if os.path.exists(folder):
        try:
            shutil.rmtree(folder)
        except Exception as e:
            print('Failed to delete %s. Reason: %s' % (folder, e))


def probar_diferentes_thresholding(img):
    from matplotlib import pyplot as plt
    ret, th63 = cv2.threshold(img, 63, 255, cv2.THRESH_BINARY)
    ret, th127 = cv2.threshold(img, 127, 255, cv2.THRESH_BINARY)
    ret, th190 = cv2.threshold(img, 190, 255, cv2.THRESH_BINARY)
    th2 = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_MEAN_C, \
                               cv2.THRESH_BINARY, 11, 2)
    th3 = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, \
                               cv2.THRESH_BINARY, 11, 2)
    otsu = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    titles = ['Original Image', 'Global Thresholding (v = 63)', 'Global Thresholding (v = 127)', 'Global Thresholding (v = 190)',
              'Adaptive Mean Thresholding', 'Adaptive Gaussian Thresholding', "otsu"]
    images = [img, th63, th127, th190, th2, th3, otsu]

    for i in range(len(images)):
        plt.subplot(math.ceil(len(images)/2.0), 2, i + 1), plt.imshow(images[i], 'gray')
        plt.title(titles[i])
        plt.xticks([]), plt.yticks([])
    plt.show()

    # https://stackoverflow.com/questions/46615554/how-to-display-multiple-images-in-one-figure-correctly
    # https://stackoverflow.com/questions/25960755/how-to-set-imshow-scale
    # fig, ax = plt.subplots(nrows=math.ceil(len(images) / 2.0), ncols=2, figsize=[50, 50])
    # for i, axi in enumerate(ax.flat):
    #     # # Hide spines, ticks, etc.
    #     # ax.axis('off')
    #     axi.imshow(images[i], 'gray')
    #     # fig.add_subplot()
    #     # ax[i,j].subplot(i,j), plt.imshow(image, 'gray')
    #     axi.set_title(titles[i])
    #     # axi.xticks([]), axi.yticks([])
    # plt.show()


def segmentar_por_linea_horizontal(imgs, paths, verbose = False):
    for idx, img in enumerate(imgs):
        BLUR_KERNEL_SIZE = (17, 17)
        STD_DEV_X_DIRECTION = 0
        STD_DEV_Y_DIRECTION = 0
        blurred = cv2.GaussianBlur(img, BLUR_KERNEL_SIZE, STD_DEV_X_DIRECTION, STD_DEV_Y_DIRECTION)
        MAX_COLOR_VAL = 255
        BLOCK_SIZE = 15

        # closing_kernel_size = np.ones((5, 5), np.uint8)
        # closing = cv2.morphologyEx(blurred, cv2.MORPH_CLOSE, closing_kernel_size) # esto era para intentar quitar el ruido externo, pero no hace na

        img_bin = cv2.adaptiveThreshold(
            ~blurred,
            MAX_COLOR_VAL,
            cv2.ADAPTIVE_THRESH_MEAN_C,
            cv2.THRESH_BINARY,
            BLOCK_SIZE,
            -2,
        )
        image_height, image_width = img_bin.shape
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(image_width*0.7), 1))
        horizontally_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, horizontal_kernel)

        contours, heirarchy = cv2.findContours(horizontally_opened, getattr(cv2, "RETR_EXTERNAL"), cv2.CHAIN_APPROX_SIMPLE)
        if verbose:
            show_contours(img, contours)
        if len(contours) >= 1:
            y_list = [x[0][1] for c in contours for x in c]
            altura_corte = min(y_list) -5 # doy un margen de 5 pixeles para asegurar que la linea horizontal se quede en la seccion inferior, y si pertenece a una tabla, vaya con ella

            block01 = img[:altura_corte, :]
            block02 = img[altura_corte:, :]

            new_imgs = imgs.copy()
            del new_imgs[0]
            new_imgs.insert(0, block02)
            new_imgs.insert(0, block01)

            filename = os.path.split(paths[idx])[-1]
            filename_sans_extension = os.path.splitext(filename)[0]

            os.remove(paths[idx])

            new_paths = paths[1:]
            for i in ["2","1"]:
                new_path = os.path.join("./transformed_pngs/", filename_sans_extension,
                                        filename_sans_extension + "_transformed_" + "pag" + str(idx).zfill(2) + "_block" + str(i).zfill(2) + ".png")
                new_paths.insert(0 , new_path)
            break # si ya ha encontrado la primera horizontal, salimos del bucle de paginas
        else:
            if idx == len(imgs): # si ha llegado a la ultima pagina sin encontrar ninguna horizontal, devolvemos lo que venia
                return imgs, paths
    return new_imgs, new_paths


def guardar_transformacion_en_disco(transformed_imgs, pdf_path, nom_transformacion=""):
    logger = logging.getLogger(__name__)
    new_paths = []
    for idx, img in enumerate(transformed_imgs):
        filename = os.path.split(pdf_path)[-1]
        filename_sans_extension = os.path.splitext(filename)[0]
        new_path = os.path.join("./transformed_pngs", filename_sans_extension, filename_sans_extension + "_" + "pag" + str(idx + 1).zfill(2) + ("_" if nom_transformacion else '') + nom_transformacion + ".png")
        bool = cv2.imwrite(new_path,
                    img)
        if bool:
            new_paths.append(new_path)
        if not bool:
            logger.info("No se ha podido guardar la imagen tras la transformacion" + nom_transformacion)
    return new_paths


def count_unreadable_chars(text: Optional[str]) -> int:
    if not text:
        return 0
    cids = re.findall('\(cid:[0-9]+\)', text, flags=re.IGNORECASE)
    return len(cids)


def decidir_tipo_pdf(pdf, bank_name):
    try:
        readable_chars = 0
        unreadable_chars = 0
        for pag in pdf.pages:
            x,y,w,h = pag.bbox
            page_area = w * h
            img_area = 0
            curr_unreadable_chars = count_unreadable_chars(pag.extract_text())
            readable_chars += (len(pag.chars) - curr_unreadable_chars)
            unreadable_chars += curr_unreadable_chars
            for img in pag.images:
                w, h = img['width'], img['height']
                img_area += w * h
            if img_area >= (float(page_area)*0.5): # si el area de las imagenes es mayor que la mitad de la pagina, o hay menos de 100 caracteres entre todas las paginas
                tipo = "ocr"
                break
            else:
                tipo = "typed_pdf"
                continue
        # if (bank_name.lower() == 'ibercajaa') and ((readable_chars / len(pdf.pages)) > 100):
        #     tipo = 'typed_pdf'
        # else:
        if readable_chars < 100:
            tipo = 'ocr'
        if (unreadable_chars / (unreadable_chars + readable_chars)) > 0.25:
            tipo = 'ocr'
    except Exception as ex:
        logger = logging.getLogger(__name__)
        logger.info("No se ha podido definir el tipo de pdf. Por defecto será OCR")
        tipo = "ocr"
    return tipo


def detectar_lineas_escaner(input_img, gc_sfm=-2, alargar_verticales_hasta=1, alargar_horizontales_hasta=20, verbose=False, dilate_iterations=1):
    BLUR_KERNEL_SIZE = (17, 17)
    STD_DEV_X_DIRECTION = 0
    STD_DEV_Y_DIRECTION = 0
    blurred = cv2.GaussianBlur(input_img, BLUR_KERNEL_SIZE, STD_DEV_X_DIRECTION, STD_DEV_Y_DIRECTION)
    MAX_COLOR_VAL = 255
    BLOCK_SIZE = 15
    SUBTRACT_FROM_MEAN = gc_sfm

    # closing_kernel_size = np.ones((5, 5), np.uint8)
    # closing = cv2.morphologyEx(blurred, cv2.MORPH_CLOSE, closing_kernel_size) # esto era para intentar quitar el ruido externo, pero no hace na

    img_bin = cv2.adaptiveThreshold(
        ~blurred,
        MAX_COLOR_VAL,
        cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY,
        BLOCK_SIZE,
        SUBTRACT_FROM_MEAN,
    )
    image_height, image_width = img_bin.shape
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(image_width), 1))  # dividido 4 es para que busque lineas mas cortas y no haya problemas con los escalones del escaneado
    horizontally_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, horizontal_kernel)  # intuitivamente parece que busca repeticiones del elemento horizontal_kernel, segun la teoria es erosion followed by dilation
    vertical_SCALE = 30  # este numero tiene que ser mas alto que el otro porque hay tablas de muy poca altura
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(image_height)))
    vertically_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)

    horizontally_dilated = cv2.dilate(horizontally_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (int(alargar_horizontales_hasta), 1)), iterations=dilate_iterations)
    vertically_dilated = cv2.dilate(vertically_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(alargar_verticales_hasta))), iterations=dilate_iterations)

    mask = horizontally_dilated + vertically_dilated
    if verbose:
        Image.fromarray(mask).show()

    if np.max(mask) == 255:
        print("no válida")
        return True
    else:
        print("válida")
        return False

def guardar_en_excel(path, df):
    xlsx_path = make_available_path(folder=r'excels', name="_".join([os.path.split(path)[-1][:-4]]), extension='xlsx')
    df.to_excel(xlsx_path)


def guardar_tb_stats_en_excel(path, df):
    xlsx_path = make_available_path(folder=r'excels', name=path, extension='xlsx')
    df.to_excel(xlsx_path)











