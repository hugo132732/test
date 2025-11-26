import pandas as pd
from .col_parser_mapping import col_parser_mapping


class TableFormatter:

    @classmethod
    def format_columns(cls, table: pd.DataFrame, col_name_to_info: dict) -> pd.DataFrame:
        for col_name, col_info in col_name_to_info.items():
            col_parser = col_parser_mapping.get(col_info['data_type'])
            if col_parser:
                table[col_name] = col_parser(table[col_name])
        return table
