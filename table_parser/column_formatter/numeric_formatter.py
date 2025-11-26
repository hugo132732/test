import re
import pandas as pd
from typing import Tuple, Optional, Any


class NumericFormatter:

    __replaces = {
        'o': '0'
    }
    __replacer = re.compile('|'.join(__replaces.keys()), flags=re.IGNORECASE)
    __digit_filter = re.compile('[^0-9]')
    __digit_and_separator_filter = re.compile('[^0-9,. ]')
    __numeric_checker = re.compile('[0-9,. ]+')

    @classmethod
    def parse(
            cls, column: pd.Series, thousands_sep: str = '', decimal_sep: str = ',',
            decimal_part_size: int = 2, discover_decimal_part_size: bool = False, check_numeric_type: bool = False
    ) -> pd.Series:
        formatted_col = []
        for value in column:
            if check_numeric_type and (not cls.__is_numeric_type(value)):
                formatted_value = value
            else:
                is_negative, formatted_value = cls.__format_value(
                    value, thousands_sep, decimal_sep, decimal_part_size, discover_decimal_part_size
                )
                if is_negative:
                    formatted_value = f'-{formatted_value}'
            formatted_col.append(formatted_value)
        return pd.Series(formatted_col, index=column.index)

    @classmethod
    def __is_numeric_type(cls, value: Any) -> bool:
        if (value is None) or pd.isna(value):
            return False
        value = str(value).strip()
        return bool(cls.__numeric_checker.fullmatch(value.strip()))

    @classmethod
    def __format_value(
            cls, value: Any, thousands_sep: str, decimal_sep: str,
            decimal_part_size: int, discover_decimal_part_size: bool
    ) -> Tuple[bool, Optional[str]]:
        if value is None or pd.isna(value):
            return False, value
        value = str(value)
        is_negative = (value.strip()[0] == '-') or (value.strip()[-1] == '-')
        value_with_replaces = cls.__replacer.sub(
            lambda m: cls.__replaces[m.group().lower()],
            value
        )
        digits_and_separators = cls.__digit_and_separator_filter.sub('', value_with_replaces).strip()
        if discover_decimal_part_size:
            decimal_part_size = cls._discover_decimal_part_size(digits_and_separators)
        digits = cls.__digit_filter.sub('', digits_and_separators)
        integer_part, decimal_part = cls.__split_number_parts(digits, decimal_part_size)
        formatted_integer_part = cls.__format_integer_part(integer_part, thousands_sep)
        if decimal_part is None:
            return is_negative, formatted_integer_part
        return is_negative, f'{formatted_integer_part}{decimal_sep}{decimal_part}'

    @staticmethod
    def _discover_decimal_part_size(value: str) -> int:
        candidates = [value.rfind(sep) for sep in ',. ']
        thousand_sep_candidates = [idx for idx in candidates if (len(value) - (idx + 1)) == 3]
        non_likely_thousand_sep_candidates = [idx for idx in candidates if (len(value) - (idx + 1)) != 3]
        selected_candidate = max(non_likely_thousand_sep_candidates + [-1])
        max_thousand_sep = max(thousand_sep_candidates + [-1])
        if (selected_candidate == -1) or (selected_candidate < max_thousand_sep):
            return 0
        return len(value) - (selected_candidate + 1)

    @staticmethod
    def __split_number_parts(number: str, decimal_part_size: int) -> Tuple[str, Optional[str]]:
        if (decimal_part_size < 1) or (decimal_part_size > len(number)):
            return number, None
        return number[:-decimal_part_size], number[-decimal_part_size:]

    @staticmethod
    def __format_integer_part(integer_part: str, thousands_sep: str) -> str:
        formatted_value = ''
        count = 0
        for idx in range(len(integer_part) - 1, -1, -1):
            if count == 4:
                formatted_value = f'{thousands_sep}{formatted_value}'
                count = 0
            formatted_value = f'{integer_part[idx]}{formatted_value}'
            count += 1
        return formatted_value
