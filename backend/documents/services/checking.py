"""Checks a template before it is stored or rendered: file safety, syntax and known placeholders."""

import difflib
import io
import re
import zipfile
from dataclasses import dataclass, field

from jinja2 import TemplateSyntaxError, nodes

from .engine import TemplateEnvironment
from .formats import DOCX, format_of_content
from .generation import open_template
from .photos import MARKED_ALT_TEXT
from .placeholders import EXTRA, FIELDS_BY_KEY, LISTS_BY_KEY, OPERATION_FIELDS_BY_KEY, PHOTO

MAX_LOOP_DEPTH = 2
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


def check_operation_template(content):
    """Template of a confirmation: Word only, just the placeholders of an operation, nothing loaded from outside."""
    if format_of_content(content) != DOCX:
        raise TemplateProblem(["Eine Einsatzbestätigung braucht eine Word-Datei (DOCX)."])
    _check_package(content)
    _check_links(content)
    return _check(content, _Checker(set(), OPERATION_FIELDS_BY_KEY, {}, photo=False))


def check_template(content, extra_keys):
    """The placeholders the file uses; raises ``TemplateProblem`` if it cannot be used."""
    _check_package(content)
    return _check(content, _Checker(set(extra_keys)))


def _check(content, checker):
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


def _check_links(content):
    """The server opens this file itself for the PDF; it must not fetch anything while doing so."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for name in archive.namelist():
            if name.lower().endswith(".xml") and _includes_file(archive.read(name)):
                raise TemplateProblem(["Die Datei bindet andere Dateien ein. Bitte den Inhalt direkt einfügen."])
            if not name.lower().endswith(".rels"):
                continue
            for link in re.findall(rb"<Relationship\b[^>]*>", archive.read(name)):
                if re.search(rb"TargetMode\s*=\s*[\"']External", link) and b"/hyperlink" not in link:
                    raise TemplateProblem(
                        ["Die Datei verweist auf Inhalte im Netz. Bitte Bilder direkt in die Datei einfügen."]
                    )


def _includes_file(part):
    """Word fields such as INCLUDETEXT; their code may be spread over several runs."""
    code = b"".join(re.findall(rb"<w:instrText\b[^>]*>([^<]*)", part)) + b" ".join(
        re.findall(rb"\bw:instr=[^>]*", part)
    )
    return any(field in code.upper() for field in (b"INCLUDE", b"DDE"))


class _Checker:
    def __init__(self, extra_keys, fields=FIELDS_BY_KEY, lists=LISTS_BY_KEY, *, photo=True):
        self.extra_keys = extra_keys
        self.fields, self.lists, self.photo = fields, lists, photo
        self.usage = Usage()
        self.problems = []

    def check_source(self, env, source):
        if MARKED_ALT_TEXT in source:
            if not self.photo:
                self.problems.append("Ein Foto ist in dieser Art von Vorlage nicht möglich.")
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
                f"Ein Platzhalter ist nicht vollständig{near}. Bitte Klammern sowie „for“/„endfor“ und „if“/„endif“ prüfen."
            )
            return
        self.visit(tree, {}, 0)

    def visit(self, node, scope, depth):
        if not isinstance(node, ALLOWED_NODES):
            self.problems.append(
                "Die Vorlage nutzt eine nicht unterstützte Anweisung. Möglich sind Platzhalter, „for“ und „if“."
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
        entry = self.lists.get(node.iter.name) if isinstance(node.iter, nodes.Name) else None
        if entry is None:
            self.problems.append(
                f"Schleifen gehen nur über diese Listen: {', '.join(self.lists)}."
                if self.lists
                else "Schleifen gibt es in dieser Art von Vorlage nicht."
            )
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
        if name == PHOTO and self.photo:
            self.usage.photo = True
            return
        # A list on its own is fine in conditions ("if material") and with "length".
        if name in self.lists:
            self.usage.lists.add(name)
            return
        if name not in self.fields:
            self.unknown(name, [*self.fields, *([PHOTO] if self.photo else [])])
            return
        self.usage.fields.add(name)

    def unknown(self, name, candidates):
        match = difflib.get_close_matches(name.lower(), candidates, n=1)
        hint = f" Meintest du „{match[0]}“?" if match else ""
        self.problems.append(f"Unbekannter Platzhalter „{name}“.{hint}")
