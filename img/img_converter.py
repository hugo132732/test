import pytesseract
import re
# from config_reader import config
# from logger import logger
import xml.etree.cElementTree as ET


def get_tesseract_path(path=r'./Utils/Configuracion.xml'):
    tree = ET.parse(path)
    root = tree.getroot()
    return eval(root.find('tesseract_path').text)

class ImgConverter:
    tesseract_path = get_tesseract_path()
    # pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe'
    pytesseract.pytesseract.tesseract_cmd = tesseract_path
    vocals_transform = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'º': 'o'}
    vocals_re = '|'.join(vocals_transform.keys())

    @staticmethod
    def imgs_to_text(imgs):
        return '\n'.join(ImgConverter.img_to_text(img) for img in imgs)

    @staticmethod
    def img_to_text(img):
        #plain_text = pytesseract.image_to_string(img, lang='spa', config='--oem 2 --psm 4 -c preserve_interword_spaces=1')
        plain_text = pytesseract.image_to_string(img, lang='spa', config=' --psm 6 -c preserve_interword_spaces=1')
        # plain_text = plain_text.replace('\n', ' ').replace('\r', ' ')
        # plain_text = re.sub(' +', ' ', plain_text).lower()
        plain_text = re.sub(ImgConverter.vocals_re, lambda m: ImgConverter.vocals_transform[m.group()], plain_text)#.lower()
        return plain_text

    @staticmethod
    def img_to_dict(img, banco=None, tesseract_config=""):
        if isinstance(tesseract_config, list):
            tesseract_config = ''.join(tesseract_config)
        if banco == "bankia":
            lang = "eng+spa"
        elif banco == "la_caixa|caixabank":
            lang = "spa+cat"
        else:
            lang = 'spa'
        data = pytesseract.image_to_data(img,
                                             lang=lang,
                                             config=tesseract_config,
                                             output_type=pytesseract.Output.DICT)
        return data

    @staticmethod
    def img_to_osd(img):
        return pytesseract.image_to_osd(img)

    @staticmethod
    def img_to_pdf(img):
        return pytesseract.image_to_pdf_or_hocr(img, extension='pdf')

    @staticmethod
    def img_to_hocr(img):
        return pytesseract.image_to_pdf_or_hocr(img, extension='hocr')

