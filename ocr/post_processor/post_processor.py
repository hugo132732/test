import io
import re
import pandas as pd
from typing import Tuple, List, Callable, Optional
from .mappings import bank_table_transforms
from .transforms import TextTransformer


class PostProcessor:

    @classmethod
    def apply_all_transforms(cls, text: str, bank_name: str) -> str:
        text = TextTransformer.merge_identical_tables(text, bank_name)
        table_name_to_transforms = bank_table_transforms.get(bank_name.lower(), {})
        text = cls.apply_table_transforms(text, table_name_to_transforms)
        text = TextTransformer.resolve_cid_chars(text)
        return text

    @classmethod
    def apply_table_transforms(cls, text: str, table_name_to_transforms: dict) -> str:
        for table_name, transforms in table_name_to_transforms.items():
            table_str = cls.__search_table(table_name, text)
            if table_str:
                title, table = cls.__make_df_from_text(table_str)
                table = cls.__apply_transforms(table, transforms)
                text = cls.__replace_table_in_text(table, title, text)
        return text

    @staticmethod
    def __replace_table_in_text(table: pd.DataFrame, title: str, text: str) -> str:
        table_starter = f'[{title}]'
        table_stopper = f'[fin tabla {title}]'
        table_regex_exp = re.escape(table_starter) + '.*?' + re.escape(table_stopper)
        table_content_csv_like = table.to_csv(sep=';', index=False, header=False, line_terminator='\n').strip()
        table_headers_csv_like = ';'.join(table.columns).strip()
        new_table_str = f'{table_starter}\n[{table_headers_csv_like}]\n{table_content_csv_like}\n{table_stopper}'
        text = re.sub(table_regex_exp, new_table_str, text, flags=(re.IGNORECASE | re.DOTALL))
        return text

    @staticmethod
    def __apply_transforms(table: pd.DataFrame, transforms: List[Callable]) -> pd.DataFrame:
        for transform in transforms:
            table = transform(table)
        return table

    @staticmethod
    def __make_df_from_text(table_str: str) -> Tuple[str, pd.DataFrame]:
        table_title, remaining_table_str = table_str.split('\n', 1)
        table_headers, remaining_table_str = remaining_table_str.split('\n', 1)
        table_content, table_end = remaining_table_str.rsplit('\n', 1)
        list_headers = table_headers[1:-1].split(';')
        table = pd.read_csv(io.StringIO(table_content), sep=';', names=list_headers, dtype=str)
        formatted_tittle = table_title[1:-1]
        return formatted_tittle, table

    @staticmethod
    def __search_table(table_name: str, text: str) -> Optional[str]:
        table_starter = f'[{table_name}]'
        table_stopper = f'[fin tabla {table_name}]'
        table_regex_exp = re.escape(table_starter) + '.*?' + re.escape(table_stopper)
        match = re.search(table_regex_exp, text, flags=(re.IGNORECASE | re.DOTALL))
        if not match:
            return None
        return match.group()
