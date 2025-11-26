import logging
import regex as re
from typing import List, Tuple, Optional
from parsers.generics import IdentificationNumberParser



class ObservationsFieldParser:

    # @staticmethod
    # def get_doc_name_pairs_from_no_line_splitted_text(text: str) -> Optional[List[Tuple[str, str]]]:
    #     match = re.search('(?<=Introducir observaciones. AUTORIZADOS: ).+?(?=(;)|(Sin\s+otro\s+particular))', text, re.DOTALL)
    #     if not match:
    #         return None
    #
    #     content = re.sub(' {2,}', ' ', match.group().replace('\n', ' ')).strip()
    #     docs = re.findall('[^ ]*[0-9][^ ]*', content)
    #     formatted_docs = list(map(lambda doc: re.sub('[^0-9A-za-z]', '', doc), docs))
    #     names = re.split('(?:^| )[^ ]*[0-9][^ ]*(?: |$)', content)
    #     names = list(filter(lambda name: name, names))
    #     return (list(zip(formatted_docs, names)), match.group(0))

    @staticmethod
    def get_doc_name_pairs_from_no_line_splitted_text_v2(text: str) -> Optional[Tuple[List[Tuple[str, str]], str]]:
        match = re.search('(?<=(?:Introducir observaciones. AUTORIZADOS: ){e<=1}).+?(?=(;)|(Sin\s+otro\s+particular))', text, re.DOTALL)
        if not match:
            return None

        content = re.sub(' {2,}', ' ', match.group().replace('\n', ' ')).strip()
        words = content.split(' ')
        doc_name_pairs = []
        idx = 0
        while idx < len(words):
            doc = IdentificationNumberParser.parse(re.sub('[^0-9A-Za-z]', '', words[idx]))
            name = ''
            idx += 1
            while idx < len(words) and not re.search('[0-9]', words[idx]):
                name += ' ' + words[idx]
                idx += 1
            doc_name_pairs.append((doc, name.lstrip()))
        return (doc_name_pairs, match.group(0))

    @staticmethod
    def get_doc_name_pairs_from_line_splitted_text(text: str) -> Optional[List[Tuple[str, str]]]:
        match = re.search('(?:OBSERVACIONES:(?:(?:BS)|\n;?)*(.+?)Sin\s+otro\s+particular){i<=1,d<=1,s<=1,e<=2}', text, re.DOTALL)
        if not match:
            return None

        content = match.groups(0)[0].strip()
        content = content.replace('BS', '')
        content = re.sub('(";)|(;")', '', content)
        content = re.sub('\n+', ' ', content)
        if re.search('(introducir)? observaciones', content):
            return None
        words = content.split(' ')
        doc_name_pairs = []
        idx = 0
        while idx < len(words):
            doc = IdentificationNumberParser.parse(re.sub('[^0-9A-Za-z]', '', words[idx]))
            name = ''
            idx += 1
            while idx < len(words) and not re.search('[0-9]', words[idx]):
                name += ' ' + words[idx]
                idx += 1
            doc_name_pairs.append((doc, name.lstrip()))
        return (doc_name_pairs, match.group(0))

    @staticmethod
    def parse(text: str) -> str:
        logger = logging.getLogger(__name__)
        doc_name_pairs = ObservationsFieldParser.get_doc_name_pairs_from_no_line_splitted_text_v2(text) \
                         or ObservationsFieldParser.get_doc_name_pairs_from_line_splitted_text(text)
        if not doc_name_pairs:
            logger.info("NO se ha parseado el campo observaciones")
            return text
        to_delete = doc_name_pairs[1]
        doc_name_pairs = doc_name_pairs[0]
        formatted_docs_names = '\n'.join(f'{doc} {name}' for doc, name in doc_name_pairs)
        text2 = text.replace(to_delete, "")
        logger.info("Se ha parseado el campo observaciones")
        return f'{text2}\n\n####PYTHON####\n\n##OBSERVACIONES##\n{formatted_docs_names}\n####'


# if __name__ == '__main__':
#
#     import glob
#
#     for txt_path in glob.glob(r'C:\KPMG\parse_txt\bbva_semana12_68txt_hash6d3ea4b6\*.txt'):
#         with open(txt_path, 'r', encoding='utf-8') as f:
#             text = f.read()
#         parsed_text = ObservationsFieldParser.parse(text)
#         if 'PYTHON' in parsed_text:
#             print(txt_path)
#             print(parsed_text)
#             print()