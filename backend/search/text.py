"""One spelling for query and data: lower case, ä=ae, ö=oe, ü=ue, ß=ss."""

import re
import unicodedata

from django.db.models import FloatField, Func, TextField

MAX_QUERY_LENGTH = 100
MAX_TOKENS = 6
MAX_SWAPS = 20
SQLITE_SOUNDING = "SEARCH_SOUNDING"

# Upper case umlauts are listed because SQLite and the C locale lower only ASCII.
_LETTERS = (("Ä", "ae"), ("Ö", "oe"), ("Ü", "ue"), ("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"))
# Spellings that sound the same in German names, applied in this order to folded text:
# Meier/Mayr, Schmidt/Schmitt, Stefan/Stephan, Christian/Kristian, Hoffmann/Hofmann, Rohde/Rode.
_SOUNDS = (
    ("-", " "),
    ("y", "i"),
    ("ei", "ai"),
    ("ie", "i"),
    ("aeu", "eu"),
    ("ph", "f"),
    ("v", "f"),
    ("c", "k"),
    ("kh", "k"),
    ("x", "ks"),
    ("d", "t"),
    ("th", "t"),
    ("tz", "z"),
    ("rh", "r"),
    *((f"{vowel}h", vowel) for vowel in "aeiou"),
    *((letter * 2, letter) for letter in "abefgklmnoprstz"),
)
_PHONE_SEPARATORS = (" ", "-", "/", "(", ")", ".")


def fold(text):
    text = unicodedata.normalize("NFC", text)
    for letter, replacement in _LETTERS:
        text = text.replace(letter, replacement)
    return text.lower()


def sound(word):
    """How a folded word sounds; equal for spellings that are easily confused."""
    for spelling, replacement in _SOUNDS:
        word = word.replace(spelling, replacement)
    return word


def swaps(word):
    """``word`` with two neighbouring letters swapped, the typing error trigrams recognise worst."""
    places = range(min(len(word) - 1, MAX_SWAPS))
    return {word[:i] + word[i + 1] + word[i] + word[i + 2 :] for i in places} - {word}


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


class Sounding(Func):
    """SQL counterpart of ``sound``. A leading space lets " word" match every word start."""

    template = f"(' ' || {_replacing(Folded.template, _SOUNDS)})"
    arity = 1
    output_field = TextField()

    def as_sqlite(self, compiler, connection, **extra):
        # That many nested calls exceed SQLite's parser, see ``register_sqlite_function``.
        return self.as_sql(compiler, connection, template=f"{SQLITE_SOUNDING}(%(expressions)s)", **extra)


def register_sqlite_function(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    connection.connection.create_function(
        SQLITE_SOUNDING, 1, lambda text: None if text is None else f" {sound(fold(text))}", deterministic=True
    )


class FoldedPhone(Func):
    template = _replacing("%(expressions)s", [(separator, "") for separator in _PHONE_SEPARATORS])
    arity = 1
    output_field = TextField()


class WordSimilarity(Func):
    """pg_trgm: how well the first text matches the most similar part of the second (0 to 1)."""

    function = "WORD_SIMILARITY"
    output_field = FloatField()
