from .column_formatter import NumericFormatter, DateFormatter, CurrencyFormatter, PercentajeFormatter

col_parser_mapping = {
    'integer': lambda column: NumericFormatter.parse(column, decimal_part_size=0),
    'integer_monetary_amount': lambda column: NumericFormatter.parse(column, decimal_part_size=0),
    'monetary_amount_with_0_decimals': lambda column: NumericFormatter.parse(column, decimal_part_size=0),
    'monetary_amount_with_2_decimals': NumericFormatter.parse,
    'monetary_amount_with_2_decimals_or_zero': NumericFormatter.parse,
    'percentage_with_2_decimals': NumericFormatter.parse,
    'percentage_with_3_decimals': lambda column: NumericFormatter.parse(column, decimal_part_size=3),
    'number_with_2_decimals': NumericFormatter.parse,
    'number_with_5_decimals': lambda column: NumericFormatter.parse(column, decimal_part_size=5),
    'monetary_amount_with_optional_decimals': lambda column: NumericFormatter.parse(column, discover_decimal_part_size=True),
    'percentage_with_optional_decimals': lambda column: PercentajeFormatter.parse(column, discover_decimal_part_size=True),
    'string_or_monetary_amount_with_2_decimals': lambda column: NumericFormatter.parse(column, check_numeric_type=True),
    'date': DateFormatter.parse,
    'currency': CurrencyFormatter.parse
}
