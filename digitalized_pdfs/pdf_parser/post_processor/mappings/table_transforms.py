from ..transforms import TableTransformer

bank_table_transforms = {
    'sabadell': {
        'Garantías prestadas': [TableTransformer.restructure_garantias_prestadas_table]
    }
}
