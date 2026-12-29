"""Checks a template before it is stored or rendered: file safety, syntax and known placeholders."""

import difflib
import io
import re
import zipfile
from dataclasses import dataclass, field

from jinja2 import TemplateSyntaxError, nodes

from .engine import TemplateEnvironment
from .formats import format_of_content
from .generation import open_template
from .photos import MARKED_ALT_TEXT
from .placeholders import EXTRA, FIELDS_BY_KEY, LISTS_BY_KEY, PHOTO

MAX_LOOP_DEPTH = 2
MAX_CUSTOM_FIELDS = 30
# Below this, short names such as "platz" would be taken for a mistyped "plz".
SIMILAR = 0.76
# Names with a meaning of their own in templates; they cannot be fields of the user.
RESERVED = {EXTRA, "loop", "self", "super", "caller", "varargs", "kwargs"}
FIELD_NAMES = "Namen eigener Felder bestehen aus Buchstaben, Ziffern und „_“, z. B. „jahr_der_ehrung“."
LOOP_FIELDS = ("index", "first", "last", "length")
FILTERS = ("upper", "lower", "length")
# Everything else (calls, arithmetic, assignments, macros, includes) is refused.
ALLOWED_NODES = (
    nodes.Template,
    nodes.Output,
    nodes.TemplateData,
    nodes.Name,
    nodes.Getattr,
    nodes.Const,
    nodes.For,
    nodes.If,
    nodes.CondExpr,
    nodes.Compare,
    nodes.Operand,
    nodes.And,
    nodes.Or,
    nodes.Not,
    nodes.Filter,
)
KNOWN_NAMES = (*FIELDS_BY_KEY, *LISTS_BY_KEY, PHOTO)
PHOTO_AS_TEXT = (
    "„foto“ ist ein Bild und kein Text. Bitte ein Bild als Platzhalter einfügen und „{{ foto }}“ in dessen "
    "Alternativtext schreiben."
)
DAMAGED = "Die Datei ist beschädigt oder kein gültiges DOCX oder PPTX."


class TemplateProblem(Exception):
    """The template cannot be used; ``messages`` say why in the user's words."""

    def __init__(self, messages):
        super().__init__(" ".join(messages))
        self.messages = messages


@dataclass
class Usage:
    fields: set = field(default_factory=set)
    extra: set = field(default_factory=set)
    lists: set = field(default_factory=set)
    photo: bool = False
    # Fields only the template knows, in the order of appearance; the user fills them in.
    custom: list = field(default_factory=list)

    @property
    def custom_fields(self):
        """For the browser; ``similar`` names the known placeholder that may have been meant."""
        return [{"key": key, "similar": _similar(key)} for key in self.custom]


def _similar(name):
    match = difflib.get_close_matches(name.casefold(), KNOWN_NAMES, n=1, cutoff=SIMILAR)
    return match[0] if match else ""


def check_template(content, extra_keys):
    """The placeholders the file uses; raises ``TemplateProblem`` if it cannot be used."""
    _check_package(content)
    checker = _Checker(set(extra_keys))
    env = TemplateEnvironment()
    try:
        template = open_template(content)
        unsupported = template.problems()
        sources = [] if unsupported else list(template.sources())
    except Exception as exc:  # python-docx, python-pptx and lxml raise many types for damaged files
        raise TemplateProblem([DAMAGED]) from exc
    if unsupported:
        raise TemplateProblem(unsupported)
    for source in sources:
        checker.check_source(env, source)
    if len(checker.usage.custom) > MAX_CUSTOM_FIELDS:
        checker.problems.append(f"Höchstens {MAX_CUSTOM_FIELDS} eigene Felder je Vorlage.")
    if checker.problems:
        raise TemplateProblem(list(dict.fromkeys(checker.problems)))
    return checker.usage


def _check_package(content):
    if format_of_content(content) is None:
        raise TemplateProblem([DAMAGED])
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            markup = [archive.read(name) for name in names if name.lower().endswith((".xml", ".rels"))]
    except (zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise TemplateProblem([DAMAGED]) from exc
    # Office never writes a DTD; it only serves entity attacks.
    if any(b"<!DOCTYPE" in part or b"<!ENTITY" in part for part in markup):
        raise TemplateProblem(["Die Datei enthält nicht erlaubte XML-Angaben."])


class _Checker:
    def __init__(self, extra_keys):
        self.extra_keys = extra_keys
        self.usage = Usage()
        self.problems = []

    def check_source(self, env, source):
        if MARKED_ALT_TEXT in source:
            self.usage.photo = True
            source = source.replace(MARKED_ALT_TEXT, "")
        # One line per paragraph, so a syntax error can name the text it is in.
        source = re.sub(r"<([wa]):p([ >])", r"\n<\1:p\2", source)
        try:
            tree = env.parse(source)
        except TemplateSyntaxError as exc:
            lines = source.split("\n")
            text = re.sub(r"<[^>]+>", "", lines[min(exc.lineno, len(lines)) - 1]).strip()
            near = f" bei „{text[:80]}“" if text else ""
            self.problems.append(
                f"Ein Platzhalter ist nicht vollständig{near}. Bitte Klammern sowie „for“/„endfor“ und „if“/„endif“ prüfen. "
                f"{FIELD_NAMES}"
            )
            return
        self.visit(tree, {}, 0)

    def visit(self, node, scope, depth):
        if not isinstance(node, ALLOWED_NODES):
            self.problems.append(
                "Die Vorlage nutzt eine nicht unterstützte Anweisung. Möglich sind Platzhalter, „for“ und „if“. "
                f"{FIELD_NAMES}"
            )
            return
        if isinstance(node, nodes.For):
            self.visit_loop(node, scope, depth)
            return
        if isinstance(node, nodes.Getattr):
            self.visit_attribute(node, scope)
            return
        if isinstance(node, (nodes.Output, nodes.Filter)) and any(
            child.name == PHOTO for child in node.iter_child_nodes() if isinstance(child, nodes.Name)
        ):
            self.problems.append(PHOTO_AS_TEXT)
            return
        if isinstance(node, nodes.Name):
            self.visit_name(node.name, scope)
            return
        if isinstance(node, nodes.Filter) and (node.name not in FILTERS or node.args or node.kwargs):
            self.problems.append(f"Der Filter „{node.name}“ wird nicht unterstützt. Möglich: {', '.join(FILTERS)}.")
            return
        for child in node.iter_child_nodes():
            self.visit(child, scope, depth)

    def visit_loop(self, node, scope, depth):
        if depth >= MAX_LOOP_DEPTH:
            self.problems.append(f"Schleifen lassen sich höchstens {MAX_LOOP_DEPTH}-fach verschachteln.")
            return
        if not isinstance(node.target, nodes.Name) or node.recursive:
            self.problems.append("Schleifen brauchen die Form „for m in material“.")
            return
        entry = LISTS_BY_KEY.get(node.iter.name) if isinstance(node.iter, nodes.Name) else None
        if entry is None:
            self.problems.append(f"Schleifen gehen nur über diese Listen: {', '.join(LISTS_BY_KEY)}.")
            return
        self.usage.lists.add(entry.key)
        inner = {**scope, node.target.name: entry, "loop": None}
        for child in [*node.body, *([node.test] if node.test else [])]:
            self.visit(child, inner, depth + 1)
        for child in node.else_:
            self.visit(child, scope, depth)

    def visit_attribute(self, node, scope):
        if not isinstance(node.node, nodes.Name):
            self.problems.append("Platzhalter haben höchstens einen Punkt, z. B. „m.artikel“.")
            return
        owner = node.node.name
        if owner == "loop" and "loop" in scope:
            if node.attr not in LOOP_FIELDS:
                self.unknown(f"loop.{node.attr}", [f"loop.{name}" for name in LOOP_FIELDS])
            return
        if owner in scope:
            keys = [entry.key for entry in scope[owner].fields]
            if node.attr not in keys:
                self.unknown(f"{owner}.{node.attr}", [f"{owner}.{key}" for key in keys])
            return
        if owner == EXTRA:
            if node.attr not in self.extra_keys:
                self.unknown(f"{EXTRA}.{node.attr}", [f"{EXTRA}.{key}" for key in self.extra_keys])
                return
            self.usage.extra.add(node.attr)
            return
        self.unknown(f"{owner}.{node.attr}", [])

    def visit_name(self, name, scope):
        if name in scope:
            self.problems.append(f"„{name}“ steht für eine ganze Zeile. Bitte ein Feld nennen, z. B. „{name}.name“.")
            return
        if name == PHOTO:
            self.usage.photo = True
            return
        # A list on its own is fine in conditions ("if material") and with "length".
        if name in LISTS_BY_KEY:
            self.usage.lists.add(name)
            return
        if name in FIELDS_BY_KEY:
            self.usage.fields.add(name)
            return
        # "Vorname" or "Straße" can only mean the known placeholder.
        if name.casefold() in KNOWN_NAMES or name in RESERVED or name.startswith("_"):
            self.unknown(name, KNOWN_NAMES)
            return
        if name not in self.usage.custom:
            self.usage.custom.append(name)

    def unknown(self, name, candidates):
        match = difflib.get_close_matches(name.casefold(), candidates, n=1)
        hint = f" Meintest du „{match[0]}“?" if match else ""
        self.problems.append(f"Unbekannter Platzhalter „{name}“.{hint}")
