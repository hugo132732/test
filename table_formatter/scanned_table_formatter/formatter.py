import re


class Formatter:

    @staticmethod
    def get_formatter(val):
        if Formatter.__is_numeric_with_separators(val):
            return Formatter._format_number_with_separators
        else:
            return lambda val: val

    @staticmethod
    def _remove_last_digit_wrong_read_by_ocr(val):
        if not Formatter.__is_numeric_with_separators(val):
            return val

        return re.sub('\.[12]$', '', val.strip())

    @staticmethod
    def _format_number_with_separators(val, decimal_positions: int) -> str:
        if not Formatter.__is_numeric_with_separators(val):
            return val

        val = str(val).strip()
        sign = '-' if val[0] == '-' else '+' if val[0] == '+' else ''
        clean_val = re.sub('[^0-9]', '', str(val))
        if len(clean_val) > decimal_positions:
            return f'{clean_val[:-decimal_positions]},{clean_val[-decimal_positions:]}'
        else:
            return f'{sign}{clean_val}'

    @staticmethod
    def _format_number_without_separators(val):
        if not Formatter.__is_numeric_without_separators(val):
            return val

        val = str(val).strip()
        sign = '-' if val[0] == '-' else '+' if val[0] == '+' else ''
        clean_val = re.sub('[^0-9]', '', str(val))
        return f'{sign}{clean_val}'


    @staticmethod
    def __is_numeric_with_separators(val) -> bool:
        return bool(re.fullmatch('[-+]?[0-9 ]+[,. ][0-9,. ]+', str(val)))

    @staticmethod
    def __is_numeric_without_separators(val) -> bool:
        return bool(re.fullmatch('[-+]?[0-9 ]+', str(val)))
