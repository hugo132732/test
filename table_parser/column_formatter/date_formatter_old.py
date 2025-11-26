import re
import pandas as pd
from typing import Any


class DateFormatter:

    __number_filter = re.compile('[^0-9]')
    __sep_searcher = re.compile('[,.\\- ]+')

    @classmethod
    def parse(cls, column: pd.Series, separator: str = '/') -> pd.Series:
        formatted_col = []
        for value in column:
            formatted_value = cls.__format_value(value, separator)
            formatted_col.append(formatted_value)
        return pd.Series(formatted_col, index=column.index)

    @classmethod
    def __format_value(cls, value: Any, separator: str) -> str:
        if value is None or pd.isna(value):
            return ''
        value = str(value)
        if len(value) < 5:
            return value
        filtered_value = cls.__number_filter.sub('', value)
        if len(filtered_value) < 8:
            return cls.__sep_searcher.sub('/', value)
        formatted_value = f'{filtered_value[:2]}{separator}{filtered_value[2:4]}{separator}{filtered_value[4:]}'
        return formatted_value
