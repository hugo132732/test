from .formatter import Formatter

formatter_col_idxs_pairs = {
    'bbva': [
        (Formatter._remove_last_digit_wrong_read_by_ocr, [-2, -1]),
        (lambda val: Formatter._format_number_with_separators(val, 2), [-4, -3, -2, -1]),
        (Formatter._format_number_without_separators, [2])
    ]
}