import re
import regex
from parsers.generics import IdentificationNumberParser
from typing import List, Tuple, Optional
import logging


class AuthSignParser:

    @staticmethod
    def get_doc_name_pairs(text: str) -> Optional[List[Tuple[str, str]]]:
        match = re.search('FIRMAS AUTORIZADAS[\n ]+.*Las firmas autorizadas.*[\n ]+((:?.+\n?)+)', text)
        if not match:
            return None
        auth_signs = match.group(1).strip()
        doc_name_pairs = []
        for line in auth_signs.split('\n'):
            try:
                doc, name = line.strip().split(' ', 1)
                formatted_doc = IdentificationNumberParser.parse((re.sub('[^0-9A-Za-z]', '', doc)))
                doc_name_pairs.append((formatted_doc, name))
            except:
                pass
        return doc_name_pairs

    @staticmethod
    def parse(text: str) -> str:
        logger = logging.getLogger(__name__)
        doc_name_pairs = AuthSignParser.get_doc_name_pairs(text)
        if not doc_name_pairs:
            logger.info("No se ha parseado las firmas autorizadas")
            return text
        if regex.search('(oficina|princiapl|descripcion){e<=2}', doc_name_pairs[0][0]):
            return text
        formatted_doc_name_pairs = '\n'.join(f'{doc} {name}' for doc, name in doc_name_pairs)
        formatted_text = re.sub('(FIRMAS AUTORIZADAS[\n ]+.*Las firmas autorizadas.*[\n ]*?\n) *(?:.+\n?)+',
                                f'\\g<1>{formatted_doc_name_pairs}',
                                text)
        logger.info("Sí se ha parseado las firmas autorizadas")
        return formatted_text
