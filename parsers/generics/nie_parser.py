import re


class NieParser:

    __control_letter_to_digit = {'X': 0,
                                 'Y': 1,
                                 'Z': 2}
    @staticmethod
    def validate(value: str) -> bool:
        return bool(re.fullmatch('[XYZ][0-9]{7,8}[A-Z]', value))
