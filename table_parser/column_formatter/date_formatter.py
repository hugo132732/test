import re
from typing import Any

import pandas as pd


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
        splitted_value = cls.__sep_searcher.split(value)
        if len(splitted_value[0]) == 4:
            splitted_value.reverse()
        splitted_value = ''.join(splitted_value)
        filtered_value = cls.__number_filter.sub('', splitted_value)
        if len(filtered_value) < 8:
            return cls.__sep_searcher.sub('/', value)
        formatted_value = f'{filtered_value[:2]}{separator}{filtered_value[2:4]}{separator}{filtered_value[4:]}'
        return formatted_value
