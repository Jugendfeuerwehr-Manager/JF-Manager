"""CSV cells that a spreadsheet must not run as a formula."""

RISKY_START = ("=", "+", "-", "@", "\t", "\r")


def safe_csv_row(values):
    """Prefix text that would start a formula; numbers stay numbers."""
    return [f"'{value}" if isinstance(value, str) and value.startswith(RISKY_START) else value for value in values]
