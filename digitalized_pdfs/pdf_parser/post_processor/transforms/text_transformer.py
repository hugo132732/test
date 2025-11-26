import re
import json

with open('Utils/digitalized_tables_info.json', 'r', encoding='utf-8') as fp:
    tables_info = json.load(fp)


class TextTransformer:

    @staticmethod
    def merge_identical_tables(text: str, bank_name: str) -> str:
        if bank_name not in tables_info:
            return text
        if bank_name == 'la_caixa|caixabank':
            return text

        for table_info in tables_info[bank_name].values():
            table_name = table_info['table_name']
            table_name_regex_like = re.escape(table_name).replace('\ ', '\s')
            regex_exp = f'\[fin tabla {table_name_regex_like}\].*?\[{table_name}\]\n\[.+?\]\n'
            text = re.sub(regex_exp, '', text, flags=re.DOTALL)
        return text

    @staticmethod
    def resolve_cid_chars(text: str, offset: int = 0) -> str:
        result = text[::].replace('Ø', 'é')
        cids = re.findall('\(cid:[0-9]+\)', text)
        for cid in set(cids):
            cid_code = re.search('[0-9]+', cid).group()
            result = result.replace(cid, chr(int(cid_code) + offset))
        return result
