from typing import List
from abc import abstractmethod


class TableSearcher:

    def __init__(self, coords_template: str = '##pag[0-9]+ [0-9]+ [0-9]+ [0-9]+ [0-9]+##'):
        self.coords_template = coords_template

    @abstractmethod
    def search(self, text_with_coords: str) -> List[str]:
        pass

