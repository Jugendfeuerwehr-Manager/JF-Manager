"""One spelling for query and data: lower case, ä=ae, ö=oe, ü=ue, ß=ss."""

import re
import unicodedata

from django.db.models import FloatField, Func, TextField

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


def _replacing(sql, replacements):
    """Nested ``REPLACE`` calls around ``sql``; only for the constants of this module."""
    for old, new in replacements:
        sql = f"REPLACE({sql}, '{old}', '{new}')"
    return sql


class Folded(Func):
    """SQL counterpart of ``fold``; built-in functions only, so it can be indexed.

    One expression with fixed SQL instead of eight nested ones: a search names it dozens of times.
    """

    template = f"LOWER({_replacing('%(expressions)s', _LETTERS)})"
    arity = 1
    output_field = TextField()


class FoldedPhone(Func):
    template = _replacing("%(expressions)s", [(separator, "") for separator in _PHONE_SEPARATORS])
    arity = 1
    output_field = TextField()


class WordSimilarity(Func):
    """pg_trgm: how well the first text matches the most similar part of the second (0 to 1)."""

    function = "WORD_SIMILARITY"
    output_field = FloatField()
