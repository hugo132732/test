import regex as re
from typing import List, Optional
from .table_searcher import TableSearcher


class BbvaTableSearcher(TableSearcher):

    def __init__(self, coords_template: str = '##pag[0-9]+ [0-9]+ [0-9]+ [0-9]+ [0-9]+##'):
        super().__init__(coords_template)
        self.table_searchers = (self.search_contract_details,)

    def search(self, text_with_coords: str) -> List[str]:
        all_tables = []
        for table_searcher in self.table_searchers:
            tables = table_searcher(text_with_coords)
            all_tables.extend([table for table in tables if table])
        return all_tables

    def search_contract_details(self, text_with_coords: str) -> List[Optional[str]]:
        # TODO: search all tables in the text not only the first one
        # TODO: avoid data out of table bottom such as page 1/1, etc
        match = re.search(
            f'({self.coords_template}Oficina {self.coords_template}principal){{e<=2}}(.+?)[\r\n]{{2}}(.+?)[\r\n]{{2}}',
            string=text_with_coords, flags=(re.DOTALL | re.IGNORECASE)
        )
        return [match.group()] if match else [None]
