import re
import pandas as pd
from typing import Iterable


class TableTransformer:

    @classmethod
    def restructure_garantias_prestadas_table(cls, table: pd.DataFrame) -> pd.DataFrame:
        common_part_rows = table[table['Destinatario'].str.contains('^[0-9]+$')]
        receiver_info_idxs = table.index[table['Destinatario'].str.contains('^[a-z]?[0-9]+[a-z]?[\t ]*[a-z]+', case=False)]
        receiver_info_pointer = 0
        series = []
        common_part_rows_list = list(common_part_rows.iterrows())
        for idx, (common_part_idx, common_part) in enumerate(common_part_rows_list):
            next_common_part_idx = common_part_rows_list[idx+1][0] if (idx+1) < len(common_part_rows_list) else None
            if receiver_info_pointer < len(receiver_info_idxs):
                receiver_info_idx = receiver_info_idxs[receiver_info_pointer]
            else:
                break
            while (receiver_info_pointer < len(receiver_info_idxs)) \
                    and (receiver_info_idx > common_part_idx) \
                    and ((next_common_part_idx is None) or (receiver_info_idx < next_common_part_idx)):
                receiver_info = table.iloc[receiver_info_idx]['Destinatario']
                receiver_nif, receiver_name = re.split('[\t ]+', receiver_info, maxsplit=1)
                receiver_info = pd.Series({'CIF_Beneficiario': receiver_nif, 'Nombre_Beneficiario': receiver_name})
                series.append(
                    pd.concat([common_part, receiver_info])
                )
                receiver_info_pointer += 1
                if receiver_info_pointer < len(receiver_info_idxs):
                    receiver_info_idx = receiver_info_idxs[receiver_info_pointer]
                else:
                    break
        if not series:
            table.insert(1, 'Hipotecaria / En póliza', table[['Hipotecaria', 'En póliza']].agg(cls.__select_first_non_na, axis=1))
            del table['Hipotecaria']
            del table['En póliza']
            return table
        table = pd.concat(series, axis=1).transpose()
        table.insert(1, 'Hipotecaria / En póliza', table[['Hipotecaria', 'En póliza']].agg(cls.__select_first_non_na, axis=1))
        del table['Hipotecaria']
        del table['En póliza']
        return table

    @staticmethod
    def __select_first_non_na(vals: Iterable) -> float:
        for val in vals:
            if not pd.isna(val):
                return val
        return float('nan')
