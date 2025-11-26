import pandas as pd
from .mapping import formatter_col_idxs_pairs
from .formatter import Formatter


class ScannedTableFormatter:

    @staticmethod
    def format_table(table: pd.DataFrame, bank_name: str) -> pd.DataFrame:
        if not formatter_col_idxs_pairs.get(bank_name.lower()):
            return table
        formatters_col_idxs_pairs = formatter_col_idxs_pairs[bank_name.lower()]
        columns = table.columns
        for formatter, col_idxs in formatters_col_idxs_pairs:
            for col_idx in col_idxs:
                col_name = columns[col_idx]
                table[col_name] = ScannedTableFormatter.format_column(table[col_name], formatter)
        return table

    @staticmethod
    def format_column(column: list, formatter=None) -> list:
        if not formatter:
            return [Formatter.get_formatter(val)(val) for val in column]
        else:
            return [formatter(val) for val in column]

