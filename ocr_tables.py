import cv2
import img.funciones_aux as aux
from PIL import Image
import os
import csv
import io
# from img.img_transformer import adaptative_thresholding
import numpy as np
import pandas as pd
from img import ImgConverter
from img import funciones_aux as aux
from scipy import stats
import logging
import re
from img import img_transformer



def extract_tables(files, banco, images, anchura_tablas, altura_tablas, gc_sfm=-2, avh=200, verbose=False):
    logger = logging.getLogger(__name__)
    results = []
    for f, im in zip(files, images):
        directory, filename = os.path.split(f)
        lista_images, images_sin_tablas = aux.find_tables(im, banco, anchura_tablas, altura_tablas, gc_sfm=gc_sfm, avh=avh, verbose=verbose)

        files = []  # files es cada elemento dentro de una pagina
        filename_sans_extension = os.path.splitext(filename)[0]
        if lista_images:
            os.remove(f)  # si hay tablas borramos el fichero de la pagina y lo dividimos en trozos
            os.makedirs(os.path.join(directory, filename_sans_extension), exist_ok=True)
            for i, item in enumerate(lista_images):
                if any([np.array_equal(item,x) for x in images_sin_tablas]):  # si algun elemento de images_sin_tablas, es igual a item, entonces es un elemento entre tablas
                    filename = "{:03d}.png".format(i)
                else:
                    filename = "{:03d}-table.png".format(i)
                # guardar las imagenes con las tablas borradas

                filepath = os.path.join(
                    directory, filename_sans_extension, filename
                )
                files.append(filepath)
                cv2.imwrite(filepath, item)
            results.append(files)  # cada elemento de results es una tupla, cuyo primer elemento es el path del fichero, y si hay tablas, el segundo elemento son cada uno de los pngs
        else:
            results.append(f)
    # flat_list_paths = [item for sublist in results for item in sublist]
    flat_list_paths = aux.flatten(results)
    # paths=[]
    for table_filenames in results:
        if not isinstance(table_filenames, (str, bytes)):
            logger.debug("\n".join(table_filenames))
        else:
            logger.debug(table_filenames)
        # paths.append(table_filenames)
    return flat_list_paths, results


def borrar_cuadricula(input_img, anchura_tablas, altura_tablas, gc_sfm=-2, alargar_verticales_hasta=1,alargar_horizontales_hasta=20, verbose=False,dilate_iterations=20, caso_de_uso=""):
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
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (int(image_width * anchura_tablas / 4), 1))  # dividido 4 es para que busque lineas mas cortas y no haya problemas con los escalones del escaneado
    horizontally_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, horizontal_kernel)  # intuitivamente parece que busca repeticiones del elemento horizontal_kernel, segun la teoria es erosion followed by dilation
    vertical_SCALE = 30  # este numero tiene que ser mas alto que el otro porque hay tablas de muy poca altura
    vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(image_height * altura_tablas)))
    vertically_opened = cv2.morphologyEx(img_bin, cv2.MORPH_OPEN, vertical_kernel)

    horizontally_dilated = cv2.dilate(horizontally_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (int(alargar_horizontales_hasta), 1)), iterations=dilate_iterations)
    vertically_dilated = cv2.dilate(vertically_opened, cv2.getStructuringElement(cv2.MORPH_RECT, (1, int(alargar_verticales_hasta))), iterations=dilate_iterations)

    mask = horizontally_dilated + vertically_dilated
    detected_lines_dilated = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)), iterations=1)
    if verbose:
        Image.fromarray(detected_lines_dilated).show()
    # # podemos sumar las dos imagenes para que las lineas se queden completamente blancas
    # output = cv2.add(input_img, detected_lines_dilated)
    # otro intento es sumale la mediana, para que se queden de un color similar al fondo
    # thresh = cv2.threshold(input_img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    # color_fondo = stats.mode(input_img, axis=None)[0]
    result = aux.pintar_mascara_con_color_fondo(input_img, detected_lines_dilated)

    # aplicamos multiply para terminar de borrar lineas que esten grisáceas o poco definidas
    result = cv2.medianBlur(result, 3)
    result = cv2.multiply(result, 1.4)

    if np.min(result) > 120 or np.mean(result) > 250: # es decir, si la images está poco contrastada
        # result = cv2.multiply(result, 0.9)
        result = result - 35


    if verbose:
        Image.fromarray(result).show()

    # cnts = cv2.findContours(vertically_dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # cnts = cnts[0] if len(cnts) == 2 else cnts[1]
    # color_fondo = stats.mode(input_img, axis=None)[0]
    # color_fondo_tuple = tuple([color_fondo.__int__()] * 3)
    # output2 = output.copy()
    # for c in cnts:
    #     cv2.drawContours(output2, [c], -1, (255, 255, 255), 2)

    # # Repair image
    # repair_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 6))
    # result = 255 - cv2.morphologyEx(255 - input_img, cv2.MORPH_CLOSE, repair_kernel, iterations=1)
    return result

def borrar_lineas_escaner(input_img, anchura_tablas, altura_tablas, gc_sfm=-2, alargar_verticales_hasta=1, alargar_horizontales_hasta=20, verbose=False, dilate_iterations=20, caso_de_uso=""):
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
        detected_lines_dilated = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)), iterations=1)
        if verbose:
            Image.fromarray(detected_lines_dilated).show()
        # # podemos sumar las dos imagenes para que las lineas se queden completamente blancas
        # output = cv2.add(input_img, detected_lines_dilated)
        # otro intento es sumale la mediana, para que se queden de un color similar al fondo
        # thresh = cv2.threshold(input_img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        # color_fondo = stats.mode(input_img, axis=None)[0]
        result = aux.pintar_mascara_con_color_fondo(input_img, detected_lines_dilated)

        # aplicamos multiply para terminar de borrar lineas que esten grisáceas o poco definidas
        result = cv2.medianBlur(result, 3)
        result = cv2.multiply(result, 1.4)

        if np.min(result) > 120 or np.mean(result) > 250:  # es decir, si la images está poco contrastada
            # result = cv2.multiply(result, 0.9)
            result = result - 35

        if verbose:
            Image.fromarray(result).show()

        # cnts = cv2.findContours(vertically_dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        # cnts = cnts[0] if len(cnts) == 2 else cnts[1]
        # color_fondo = stats.mode(input_img, axis=None)[0]
        # color_fondo_tuple = tuple([color_fondo.__int__()] * 3)
        # output2 = output.copy()
        # for c in cnts:
        #     cv2.drawContours(output2, [c], -1, (255, 255, 255), 2)

        # # Repair image
        # repair_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 6))
        # result = 255 - cv2.morphologyEx(255 - input_img, cv2.MORPH_CLOSE, repair_kernel, iterations=1)
        return result


    # results = []
    # for f, im in zip(files, images):
    #     directory, filename = os.path.split(f)
    #     im2 = aux.get_contours(im, banco, retrieval_mode="RETR_EXTERNAL", anchura_tablas=anchura_tablas, altura_tablas=altura_tablas, gc_sfm=gc_sfm, verbose=verbose, alargar_verticales_hasta=avh, borrar_cuadricula=True)
    #
    #     cv2.imwrite(f, im2)
    #     results.append(files)  # cada elemento de results es una tupla, cuyo primer elemento es el path del fichero, y si hay tablas, el segundo elemento son cada uno de los pngs
    #
    # for table_filenames in results:
    #     if not isinstance(table_filenames, (str, bytes)):
    #         print("\n".join(table_filenames))
    #     else:
    #         print(table_filenames)
    #     # paths.append(table_filenames)
    # return flat_list_paths, results


def extract_cells(f, banco, anchura_tablas, altura_tablas, gc_sfm, alargar_vert_hasta_detecc_celdas, dp, addBorder=True, verbose=False):
    """devuelve los paths de cada una de las celdas de la tabla"""
    logger = logging.getLogger(__name__)
    results = []
    directory = f[:-4]
    log_directory = directory.replace("transformed_pngs", "log_tablas")
    filename = os.path.split(f)[1]
    table = cv2.imread(f, cv2.IMREAD_GRAYSCALE)
    if addBorder:
        table = cv2.copyMakeBorder(
            table,
            top=2,
            bottom=2,
            left=2,
            right=2,
            borderType=cv2.BORDER_CONSTANT,
            value=[0, 0, 0]
        )
    rows = aux.extract_cell_images_from_table(table, log_directory, banco, anchura_tablas, altura_tablas, dp=dp, gc_sfm=gc_sfm, avh_dc=alargar_vert_hasta_detecc_celdas, verbose=verbose)  # devuelve rows, cada sublista de rows es una fila de la tabla, y cada elemento de la sublista es una celda
    # for row in rows:
    #     for cell in row:
    #         Image.fromarray(cell).show()
    #         print(np.std(cell))
    # rows2 = [[cell for cell in row] for row in rows]
    cell_img_dir = os.path.join(directory, "cells")
    os.makedirs(cell_img_dir, exist_ok=True)
    cells_paths = []
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            cell_filename = "{:03d}-{:03d}.png".format(i, j)
            path = os.path.join(cell_img_dir, cell_filename)
            cv2.imwrite(path, cell)
            cells_paths.append(path)
            logger.debug(path)
    return cells_paths


def remove_background(img):
    flattened = img.flatten()
    mean = flattened.mean()
    mean = flattened[flattened < mean].mean()
    img[img > mean] = 255
    return img


def ocr_cells(image_file, tess_args, data_for_Train=False, ocr_cells_SUBTRACT_FROM_MEAN=0, banco="", df_conf=""):
    directory, filename = os.path.split(image_file)
    filename_sans_ext, ext = os.path.splitext(filename)
    image = cv2.imread(image_file, cv2.IMREAD_GRAYSCALE)
    if banco in ["bbva", "la_caixa|caixabank"]: # debido a que bbva tiene celdas con fondos grises, negros y blancos, emjor no hago threshold para este banco
        # print("media de la celda debug: " + str(np.mean(image)))
        if np.mean(image) < 60:
            image2 = image.copy()
            image2[image2 > 100] = 255
            image2 = cv2.threshold(image2, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        elif np.mean(image) < 175:  # con esto intentamos comprobar si es lo suficientemente oscura como para ser fondo negro, en cuyo caso, la dejamos como está, y sino invertimos
            image2 = image.copy()
            # image2[image2 > 100] = 255
            # image2 = remove_background(image2)
            if banco == "la_caixa|caixabank":
                image2 = cv2.threshold(image2, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
            elif banco == "bbva":
                image2 = cv2.threshold(~image2, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        else:
            image2 = cv2.threshold(~image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        # image2 = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1] # un otsu parece que tambien funciona pero no me la juego
    else:  # yo creo que aqui se deberia quitar este else y poner un otsu para todos los bancos
        # image2 = cv2.threshold(~image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
        image2 = ~image
        # image2 = cv2.threshold(~image, np.mean(image) + ocr_cells_SUBTRACT_FROM_MEAN, 255, cv2.THRESH_TRUNC)[1]  # image2 debe ser fondo oscuro y texto claro
    cropped = aux.crop_to_text(image2, banco, verbose=False)
    # kernel = np.array([[1, 1, 1],
    #                    [1, 3, 1],
    #                    [1, 1, 1]], dtype=np.float)
    # cropped = cv2.threshold(cropped, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    # Image.fromarray(~cropped).show()

    # cropped = cv2.filter2D(cropped, ddepth=-1, kernel=kernel)

    # opened = cv2.morphologyEx(cropped, cv2.MORPH_OPEN, kernel)
    # Image.fromarray(~opened).show()
    import pytesseract
    # txt_prueba = pytesseract.image_to_string(~opened, config='--psm 4 -c preserve_interword_spaces=1 tessedit_char_whitelist=0123456789,')
    # print(txt_prueba)
    # cropped = cv2.ximgproc.thinning(cropped, cv2.THINNING_GUOHALL)
    cropped = ~cropped
    # cropped = cv2.threshold(~cropped, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    # opened = img_transformer.opening(cropped, 9)
    # cropped = opened

    # total_px = len(cropped.flatten())
    # if (cropped >= 255).sum() / total_px > 0.5: # si el fondo es verdaderamento blanco, nos aprovechamos y ampliamos un poco porque parece que mejora la precision de tesseract
    #     cropped = cv2.copyMakeBorder(cropped, 150, 150, 150, 150, cv2.BORDER_CONSTANT, value=(255, 255, 255))

    ocr_data_dir = os.path.join(directory, "ocr_data")
    os.makedirs(ocr_data_dir, exist_ok=True)
    out_imagepath = os.path.join(ocr_data_dir, filename)
    out_txtpath = os.path.join(ocr_data_dir, "{}.gt.txt".format(filename_sans_ext))
    if data_for_Train:
        cv2.imwrite(out_imagepath, cropped)
    # if banco == "caixabank":
    #     data = ImgConverter.img_to_dict(image, banco="caixabank", tesseract_config=tess_args)
    #     df = pd.DataFrame(data)
    #     txt = aux.df_to_text(df, -1)
    # else:
    opciones = [cropped] # nos quedaremos con el primero en el que encuentre algo de text
    escapes = ''.join([chr(char) for char in range(1, 32)])
    translator = str.maketrans('', '', escapes)

    if np.min(cropped) == 255 or np.max(cropped) == 0 or np.std(cropped) < 5:
        txt = "BS"
    else:
        for i in opciones:
            txt, df_conf = aux.ocr_image(i, banco, config=" ".join(tess_args), df_conf=df_conf)
            if txt.translate(translator) != "":
                break

        # si despues de intentar extraer texto de las 3 posibles imagenes aun no hay nada, casi seguro que es porque con el psm 4 no detecta una letra suelta. Lo volvemos a intentar con psm 7 y sin lenguaje, porque sino intenta transformar el caracter en una palabra con sentido y no es preciso
        if txt.translate(translator) == "":
            for i in opciones:
                txt, df_conf = aux.ocr_image(i, lang = "", config='--psm 7 -c preserve_interword_spaces=1', df_conf=df_conf) # cuando no encuentra nada es necesario esto: sin lenguaje y psm 7 en lugar de 4
                if txt.translate(translator) != "":
                    break

    # if banco not in ["bbva", "caixabank"]:
    txt = re.sub(r'\n+', ' ', txt) # dentro de cada celda no queremos saltos de linea, asi que los sustituimos por espacio. Excepto en bbva por el producto OBSERVACIONES
    if banco == "bbva":
        txt = txt.replace("'|", "")
        txt = txt.replace('"|', '')
        txt = txt.replace("|", "")
    # aqui se acabaria el if de caixabank si al final decido mantenerlo

    # elimina del texto todos los caracteres de escape
    escapes = ''.join([chr(char) for char in range(1, 32)])
    if banco in ["la_caixa|caixabank", "bbva"]:
        escapes = escapes.replace("\n", "")
    translator = str.maketrans('', '', escapes)
    txt3 = txt.translate(translator)
    # elimina del texto los caracteres de escape al inicio y al final
    txt3 = txt3.strip()
    # print(txt3)
    with open(out_txtpath, "w") as txt_file:
        txt_file.write(txt3)
    return out_txtpath, df_conf


def text_files_to_csv(files, banco):
    """Files must be sorted lexicographically
    Filenames must be <row>-<colum>.txt.
    000-000.txt
    000-001.txt
    001-000.txt
    etc...
    """
    rows = []
    for f in files:
        directory, filename = os.path.split(f)
        with open(f) as of:
            txt = of.read()
        row, column = map(int, filename.split(".")[0].split("-"))
        if row == len(rows):  # si es el primer elemento de la fila: añade una nueva lista vacia en la que se meteran las celdas de la fila
            rows.append([])
        rows[row].append(txt)

    csv_file = io.StringIO()
    writer = csv.writer(csv_file, delimiter=';')

    writer.writerows(rows)

    return csv_file.getvalue()

# image_filename = r'./test/pag01_0_original.png'
# image = cv2.imread(image_filename)
# images = aux.find_tables(image, verbose=False)
#
# cell_images_rows = aux.extract_cell_images_from_table(images[0], verbose=False) # esta funcion hay que meterla en un bucle de imagenes
# # lo que devuelve es una lista de listas, cada lista grande es una fila, y cada elemento de esta es una celda
#
# cell_image = aux.crop_to_text(cell_images_rows[0][0])
#
# cell_text = aux.ocr_image(cell_image, "--psm 7")
#
# # cv2.imwrite("test/example-table.png", image)
# for img in cell_images_rows:
#     Image.fromarray(img).show()
#
#
#
# Image.fromarray(image).show()
