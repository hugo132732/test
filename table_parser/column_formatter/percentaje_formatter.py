from .numeric_formatter import NumericFormatter


class PercentajeFormatter(NumericFormatter):

    @staticmethod
    def _discover_decimal_part_size(value: str) -> int:
        candidates = [value.rfind(sep) for sep in ',. ']
        selected_candidate = max(candidates)
        if selected_candidate == -1:
            return 0
        return len(value) - (selected_candidate + 1)