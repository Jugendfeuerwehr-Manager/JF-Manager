"""One spelling for query and data: lower case, ä=ae, ö=oe, ü=ue, ß=ss."""

import re
import unicodedata

from django.db.models import FloatField, Func, Value
from django.db.models.functions import Lower, Replace

MAX_QUERY_LENGTH = 100
MAX_TOKENS = 6

# Upper case umlauts are listed because SQLite and the C locale lower only ASCII.
_LETTERS = (("Ä", "ae"), ("Ö", "oe"), ("Ü", "ue"), ("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))
_PHONE_SEPARATORS = (" ", "-", "/", "(", ")", ".")


def fold(text):
    text = unicodedata.normalize("NFC", text)
    for letter, replacement in _LETTERS:
        text = text.replace(letter, replacement)
    return text.lower()


def clean_query(text):
    """Printable characters only (PostgreSQL rejects NUL), single spaces."""
    printable = "".join(char if char.isprintable() else " " for char in text)
    return " ".join(printable.split())


def tokens(query):
    return list(dict.fromkeys(fold(query).split()))[:MAX_TOKENS]


def phone_token(token):
    """``token`` without separators if it can be part of a phone number, else an empty string."""
    if not re.fullmatch(r"[\d+()/.\-]+", token):
        return ""
    return "".join(char for char in token if char not in _PHONE_SEPARATORS)


def folded(path):
    """SQL counterpart of ``fold``; built-in functions only, so it can be indexed."""
    expression = path
    for letter, replacement in _LETTERS:
        expression = Replace(expression, Value(letter), Value(replacement))
    return Lower(expression)


def folded_phone(path):
    expression = path
    for separator in _PHONE_SEPARATORS:
        expression = Replace(expression, Value(separator), Value(""))
    return expression


class WordSimilarity(Func):
    """pg_trgm: how well the first text matches the most similar part of the second (0 to 1)."""

    function = "WORD_SIMILARITY"
    output_field = FloatField()
