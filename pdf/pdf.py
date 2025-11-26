import re
import cv2
#import pdftotext
import numpy as np
from PIL import Image
from pdf2image import convert_from_path
# from logger import logger


class Pdf:



    @staticmethod
    def read_img(img_path):
        stream = open(img_path, "rb")
        bytes = bytearray(stream.read())
        numpyarray = np.asarray(bytes, dtype=np.uint8)
        img = cv2.imdecode(numpyarray, 0)
        return img

    @staticmethod
    def save_img(img_array, img_path):
        img = Image.fromarray(img_array)
        img.save(img_path)

    @staticmethod
    def pdf_to_imgs(pdf_path, verbose, dpi=400):
        pdf_name = re.split(r'\\|/', pdf_path)[-1]
        # logger.info(f'Convirtiendo el PDF {pdf_name} a imágenes')
        try:
            img_pages = convert_from_path(pdf_path, dpi=dpi)
        except:
            img_pages = convert_from_path(pdf_path, dpi=400)
        if verbose:
            for page_num, img_page in enumerate(img_pages):
                img_path = f'.\\imgs\\{pdf_name}_{page_num + 1}.png'
                img_page.save(img_path)
        return [img_page for img_page in img_pages]