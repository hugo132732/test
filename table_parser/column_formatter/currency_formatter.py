import pandas as pd
from typing import Any


class CurrencyFormatter:

    @classmethod
    def parse(cls, column: pd.Series) -> pd.Series:
        formatted_col = []
        for value in column:
            formatted_value = cls.__format_value(value)
            formatted_col.append(formatted_value)
        return pd.Series(formatted_col, index=column.index)

    @staticmethod
    def __format_value(value: Any) -> str:
        if (value is None) or pd.isna(value):
            return ''
        value = str(value)
        return value.replace(' ', '')
