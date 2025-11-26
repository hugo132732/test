import json
from typing import Tuple

import pandas as pd

from table_parser.digitalized_table_parser.dig_table_parser import DigTableParser
from table_parser.table_formatter import TableFormatter


def get_pattern(word: str) -> tuple:
    """
    This function simulates patterns and check if them are possible or not.
    The return the longest pattern (shortest word)
    """
    matches = []
    for pattern_size in range(1, (len(word) // 2) + 1):  # The maximum pattern size is half a word
        if len(word) % pattern_size == 0:  # Pattern size must split the word in equal character number
            sub_words = [word[i:i + pattern_size] for i in range(0, len(word), pattern_size)]
            match = True
            for sub_word in sub_words:
                eq = all(char == sub_word[0] for char in sub_word)
                if not eq:
                    match = False
                    break
            if match:
                matches.append((word[::pattern_size], pattern_size))
    return matches[-1]


def rebuild_string(text: str):
    new_string_content = []
    for cell_string in text.split("\t"):
        new_cell_content = []
        for word in cell_string.split(" "):
            if word.isdigit() and len(word) < 6 or len(
                    word) == 1:  # Special rule for only numeric values smaller than size 6
                new_word = word
            else:
                new_word, _ = get_pattern(word)
            new_cell_content.append(new_word)
        new_string_content.append(" ".join(new_cell_content))
    return " ".join(new_string_content)


class DigDuplicatedCharsTableParser(DigTableParser):
    with open('Utils/currencies.json', 'r', encoding='utf-8') as fp:
        currencies = json.load(fp)['currencies']
    currencies_re = '|'.join(' ?'.join(curr.lower()) for curr in currencies)

    @classmethod
    def parse(cls, df: pd.DataFrame, page_width: float, table_info: dict) -> Tuple[pd.DataFrame, str, str]:
        col_name_to_info = table_info['col_name_to_info']
        df = cls._add_row_numbers_to_df(df)
        df = cls._add_change_continue_to_df(df)
        df_text_by_row = cls._group_text_by_row(
            df)  # df.groupby(['row']).agg(text=('text', ' '.join), row=('row', 'first'))
        df_text_by_row['text'] = df_text_by_row['text'].apply(rebuild_string)
        df_text_by_row_no_header, prev_text = cls._drop_table_headers(df_text_by_row, table_info)
        table, post_text = cls._make_table(df_text_by_row_no_header, page_width, col_name_to_info)
        formatted_table = TableFormatter.format_columns(table, col_name_to_info)
        return formatted_table, prev_text, post_text
