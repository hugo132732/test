from .nif_parser import NifParser
from .nie_parser import NieParser
from .cif_parser import CifParser


class IdentificationNumberParser:

    @staticmethod
    def parse(value: str) -> str:
        if NieParser.validate(value) or CifParser.validate(value):
            return value
        else:
            return NifParser.parse(value)