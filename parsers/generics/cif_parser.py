import re


class CifParser:

    @staticmethod
    def validate(value: str) -> bool:
        return bool(re.fullmatch('^([ABCDEFGHJKLMNPQRSUVW])([0-9]{7})([0-9A-J])$', value))