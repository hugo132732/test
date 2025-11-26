import re


class NifParser:

    __dni_letters = ['T', 'R', 'W', 'A', 'G', 'M', 'Y', 'F', 'P', 'D', 'X', 'B',
                     'N', 'J', 'Z', 'S', 'Q', 'V', 'H', 'L', 'C', 'K', 'E']
    __dni_dim = 9

    @staticmethod
    def validate(value: str) -> bool:
        if not value:
            return False
        if re.fullmatch(f'[0-9]{{1,{NifParser.__dni_dim}}}[A-Za-z]', value):
            return NifParser.__calc_dni_letter(int(value[:-1])).upper() == value[-1].upper()
        return False

    @staticmethod
    def parse(value: str) -> str:
        if not value:
            return value
        return NifParser.__format_nif(value).upper()

    @staticmethod
    def __format_nif(nif: str) -> str:
        formatted_nif = re.sub('[^0-9A-Za-z]', '', nif)
        if not re.fullmatch('[0-9]+[A-Za-z]?', formatted_nif):
            return nif
        formatted_nif = NifParser.__remove_zeros_from_left(formatted_nif)
        formatted_nif = formatted_nif[:NifParser.__dni_dim]
        if formatted_nif[-1].isdigit() and len(formatted_nif) < NifParser.__dni_dim:
            return f'{formatted_nif}{NifParser.__calc_dni_letter(int(formatted_nif)).upper()}'.zfill(NifParser.__dni_dim + 1)
        else:
            return f'{formatted_nif[:-1]}{NifParser.__calc_dni_letter(int(formatted_nif[:-1])).upper()}'.zfill(NifParser.__dni_dim + 1)

    @staticmethod
    def __calc_dni_letter(dni_number: int) -> str:
        return NifParser.__dni_letters[dni_number % 23]

    @staticmethod
    def __remove_zeros_from_left(nif: str) -> str:
        while (len(nif) > 1) and (nif[0] == '0'):
            nif = nif[1:]
        return nif


if __name__ == '__main__':
    print(NifParser.parse('01234567811111'))
    print(NifParser.parse('12345678W'))
    print(NifParser.validate(NifParser.parse('10123456788')))