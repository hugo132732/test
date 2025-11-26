import cv2
import numpy as np
import ctypes
import os
from deskew import deskew
from img.funciones_aux import get_contours, pintar_mascara_con_color_fondo, show_contours, borrar_transformed_pngs_de_esta_carta
import logging
import pytesseract
import re
import math

# LIB_PATH = r'.\img_lib\dll\img_processor_lib.dll'
# IMG_LIB = ctypes.CDLL(LIB_PATH)




def img_to_cmatrix(arr_img):
    rows = arr_img.shape[0]
    ctypes_arrays = [np.ctypeslib.as_ctypes(array) for array in arr_img]
    c_matrix = (ctypes.POINTER(ctypes.c_ubyte) * rows)(*ctypes_arrays)
    return c_matrix


def original(img, param):
    return img


def resize(img, scale_percent=40):
    width = int(img.shape[1] * scale_percent / 100)
    height = int(img.shape[0] * scale_percent / 100)
    dim = (width, height)
    return cv2.resize(img, dim, interpolation=cv2.INTER_AREA)


def remove_tables(img):
    rows, cols = img.shape
    c_matrix = img_to_cmatrix(img)
    IMG_LIB.remove_tables(c_matrix, rows, cols)
    return img


def remove_background(img):
    rows, cols = img.shape
    c_matrix = img_to_cmatrix(img)
    IMG_LIB.remove_background(c_matrix, rows, cols)
    return img


# get grayscale image
def get_grayscale(image, param):
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


# noise removal
def remove_noise(image, param):
    param = int(param)
    return cv2.medianBlur(image, param)


# thresholding
def thresholding(image, param):
    param = int(eval(param))
    # image = cv2.threshold(image, param, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    image = cv2.threshold(image, param, 255, 0)[1]
    return image


def adaptive_thresholding(image, param):
    param = int(eval(param))
    image = cv2.adaptiveThreshold(image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, param, 2)
    return image


def otsu_thresholding(image, param):
    image = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    return image


def mean_thresholding(image, param):
    param = int(eval(param))
    ret, image = cv2.threshold(image, np.mean(image) - param, 255, cv2.THRESH_TRUNC)
    return image


def contrast(image, param):
    return cv2.multiply(image, float(param))


# dilation
def dilate(image, param):
    param = int(param)
    kernel = np.ones((param, param), np.uint8)
    return cv2.dilate(image, kernel, iterations=1)


# erosion
def erode(image, param):
    param = int(param)
    kernel = np.ones((param, param), np.uint8)
    return cv2.erode(image, kernel, iterations=1)


# dilate
def dilate(image, param):
    kernel = np.ones((param, param), np.uint8)
    return cv2.dilate(image, kernel, iterations=1)


# opening - erosion followed by dilation
def opening(image, param):
    kernel = np.ones((param, param), np.uint8)
    return cv2.morphologyEx(image, cv2.MORPH_OPEN, kernel)


# canny edge detection
def canny(image):
    return cv2.Canny(image, 100, 200)


def crop_width(image, param):
    param = float(param)
    h, w = image.shape
    return image[:, int(w * (param / 2)): int(w - (w * (param / 2)))]


def crop_left(image, param):
    param = float(param)
    h, w = image.shape
    return image[:, int(w * (param)):]


def crop_height(image, param):
    param = float(param)
    h, w = image.shape
    return image[int(h * (param / 2)): int(h - (h * (param / 2))), :]


def crop_right_if_landscape(image, param):
    param = float(param)
    h, w = image.shape
    if w / h > 1.05:  # si es apaisado
        return image[:, : int(w - (w * (param)))]
    else:
        return image


def borrar_dashed_horizontal(image, param):
    mylist = param.split(",")
    paramList = list(map(float, mylist))
    mask = get_contours(input_img=image, banco="", retrieval_mode="RETR_EXTERNAL", anchura_tablas=paramList[0], altura_tablas=1, gc_sfm=-2, verbose=False, alargar_horizontales_hasta=paramList[1], alargar_verticales_hasta=1, dilate_iterations=1, borrar_cuadricula=False, caso_de_uso="borrar_dashed_horizontal")
    contours, heirarchy = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cnts = [c for c in contours if cv2.boundingRect(c)[2] > (image.shape[1] * 0.15)]  # exige que el ancho de la linea sea el 75% del ancho de la imagen al menos
    cnts = [c for c in cnts if cv2.boundingRect(c)[3] < 20]  # exige que la altura sea menor que 4 pixeles
    if len(cnts) == 0:
        return image
    # show_contours(image, cnts)
    mask = np.zeros(image.shape, np.uint8)
    cv2.drawContours(mask, cnts, -1, (255), 1)
    mask_dilated = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, (image.shape[1] * 2, 12)), iterations=1)
    newImage = pintar_mascara_con_color_fondo(image, mask_dilated)
    return newImage


def matching_template_imgs(oriImgs, imgs, path_template, verbose, transformaciones, parametros):
    return [matching_template(oriImgs[idx], img, path_template, transformaciones, parametros, verbose=verbose,
                              numPag=idx + 1) for idx, img in enumerate(imgs)]


def matching_template(oriImg, image, path_template, transformaciones, parametros, verbose, numPag, threshold=0.99):
    """busca un patron en una imagen y si lo ha encontrado extrae esa zona de interes, le aplica las transformaciones
    definidas en congifuracion.xml y lo vuelve a pegar sobre la imagen
    Puede encontrar el patron varias veces o ninguna"""
    """ Resultado: Es complicado encontrar un umbral de similitud para que funcione correctamente"""

    template = cv2.imread(path_template, 0)
    w, h = template.shape[::-1]

    img = image.copy()
    # Antes de aplicar template Matching hay que asegurarse que el template no es mas grande que la imagen, esto sucede cuando la pagina esta escaneada en vertical
    # y el template es grande
    for idx, (i, j) in enumerate(zip(img.shape, template.shape)):
        if j > i:
            return image
    # Apply template Matching
    try:
        res = cv2.matchTemplate(oriImg, template, cv2.TM_CCORR_NORMED)  # cv2.TM_CCOEFF_NORMED
    except cv2.error as ex:
        return image
    loc = np.where(res >= threshold)
    for pt in zip(*loc[::-1]):
        x = oriImg[pt[1]:pt[1] + h, pt[0]:pt[0] + w]
        z = transform_img2(x, transformaciones=transformaciones, parametros=parametros, verbose=verbose, numPag=numPag)
        img[pt[1]:pt[1] + h, pt[0]:pt[0] + w] = z
    return img


def transform_imgs(imgs, guardar_transformaciones, transformaciones, parametros, banco, parametros_tablas, habilitar_enderezar, path):
    borrar_transformed_pngs_de_esta_carta(path)


    return map(list, zip(*
                         [transform_img2(img, transformaciones, parametros, banco, parametros_tablas, guardar_transformaciones=guardar_transformaciones, numPag=idx + 1, path=path, habilitar_enderezar=habilitar_enderezar)
                          for idx, img in enumerate(imgs)]
                         ))


def transform_img2(img, transformaciones, parametros, banco, pt, guardar_transformaciones, numPag, path, habilitar_enderezar=False):
    logger = logging.getLogger(__name__)
    filename = os.path.split(path)[-1]
    filename_sans_extension = os.path.splitext(filename)[0]
    if not isinstance(img, (np.ndarray, np.generic)):
        img = np.array(img)

    os.makedirs(os.path.join("./transformed_pngs", filename_sans_extension), exist_ok=True)

    for idx, transform in enumerate(transformaciones):
        logger.debug("Se aplica la transformación {} a la página {}".format(transform, numPag))
        func = eval(transform)
        img = func(img, parametros[idx])
        if guardar_transformaciones:
            new_path = os.path.join("./transformed_pngs", filename_sans_extension, filename_sans_extension + "_" + "pag" + str(numPag).zfill(2) + "_" + str(
                idx) + "_" + transform + ".png")
            cv2.imwrite(new_path,
                        img)  # si verbose, guardamos en test cada paso de las transformaciones
    # cambiar la orientacion si es necesario
    img = fix_orientation(img, numPag, guardar_transformaciones, filename_sans_extension, numPag, idx = idx+1)
    # if habilitar_enderezar:
    #     # logger.info("Se va a enderezar la imagen")
    #     img, angle = deskew(img, verbose=verbose)
    #     logger.info("Se ha enderezado {} grados la página {}".format(round(angle, 1), numPag))
    # if banco in ["bankinter", "ibercaja", "santander|bsch", "abanca", "sabadell"]:

    return img, ""


def get_image_size(img):
    height, width, *channels = img.shape
    print("height: {}\n width: {}\n channels: {}\n".format(height, width, channels))
    print("type: {}\n".format(img.dtype))
    print("dtype: {}\n".format(type(img)))


def fix_orientation(img, pag, guardar_transformaciones, filename_sans_extension, numPag, idx):
    logger = logging.getLogger(__name__)
    try:
        img_for_orientation = crop_height(img, 0.25)
        img_for_orientation = crop_width(img_for_orientation, 0.25)
        osd = pytesseract.image_to_osd(img_for_orientation, output_type=pytesseract.Output.DICT)
    except:
        logger.info("No se ha podido estimar la orientación de la página {}, posiblemente esté en blanco. No pasa nada, se procesa igualmente".format(pag))
        return img
    angle = osd.get('orientation')
    if angle == 90 and osd.get('orientation_conf')>5:
        rotated = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        rotation = -90
    elif angle == 270 and osd.get('orientation_conf')>5:
        rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        rotation = 90
    # elif angle == 180 and osd.get('orientation_conf')>5:
    #     rotated = cv2.rotate(img, cv2.ROTATE_180)
    #     rotation = 180
    else:
        rotated = img.copy()
        rotation = 0

    if rotation !=0:
        logger.info("Se ha rotado {} grados la pagina {} ".format(rotation, pag))
    elif rotation == 0:
        logger.debug("Se ha rotado {} grados la pagina {} ".format(rotation, pag))

    if guardar_transformaciones:
        out = np.hstack([hacer_cuadrada(img), hacer_cuadrada(rotated)])
        cv2.imwrite(os.path.join("./transformed_pngs",filename_sans_extension, filename_sans_extension + "_" + "pag" + str(numPag).zfill(2) + "_" + str(idx) + "_fixed_orientatation" + ".png"), out)

    return rotated


def hacer_cuadrada(img):
    h, w = img.shape
    if h > w:
        delta1 = math.floor((h - w) / 2)
        delta2 = math.ceil((h - w) / 2)
        square = cv2.copyMakeBorder(img, 0, 0, delta1, delta2, cv2.BORDER_CONSTANT)
    elif w > h:
        delta1 = math.floor((w-h) / 2)
        delta2 = math.ceil((w-h) / 2)
        square = cv2.copyMakeBorder(img, delta1, delta2, 0, 0, cv2.BORDER_CONSTANT)
    return square


def save_transformed_images(img, numPag, nomCarta, nom_transformacion):
    filename = nomCarta
    filename_sans_extension = os.path.splitext(filename)[0]

    os.makedirs(os.path.join("./transformed_pngs", filename_sans_extension), exist_ok=True)
    new_path = os.path.join("./transformed_pngs/", filename_sans_extension,
                            filename_sans_extension + "_transformed_" + "pag" + nom_transformacion + str(numPag).zfill(2) + ".png")
    bool = cv2.imwrite(new_path,
                img)  # guardamos la imagen despues de la ultima transformacion
    if not bool:
        logger = logging.getLogger(__name__)
        logger.info("No se ha podido guardar la imagen tras las transformaciones")
    return img, new_path
