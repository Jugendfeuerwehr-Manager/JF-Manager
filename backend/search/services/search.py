"""Finds records the user may see. Every restriction is part of the database query.

A field takes part only where the user may read it, before anything is compared.
Hits, ranking and "more available" therefore say nothing about hidden data.
"""

from dataclasses import dataclass, field

from django.db import connection
from django.db.models import BooleanField, Case, F, FloatField, IntegerField, Q, TextField, Value, When, Window
from django.db.models.functions import Concat, Greatest, RowNumber

from search.indexes import trigram_available
from search.providers import providers
from search.text import Folded, FoldedPhone, Sounding, WordSimilarity, fold, phone_token, sound, swaps, tokens

SHORT_TOKEN = 2
SOUND_MIN_LENGTH = 4
TYPO_MIN_LENGTH = 4
TYPO_THRESHOLD = 0.5

SCORE_CODE, SCORE_WORD_START, SCORE_TITLE, SCORE_OTHER, SCORE_SOUND = 1000, 100, 60, 30, 10


@dataclass
class Hits:
    records: list = field(default_factory=list)
    has_more: bool = False


class _Matcher:
    """Turns the entered words into conditions on the fields this user may read."""

    def __init__(self, provider, access, query):
        self.provider = provider
        self.access = access
        self.model = provider.model
        self.tokens = tokens(query)
        self.code = fold(query)
        self.aliases = {}
        self.fields = []
        for number, search_field in enumerate(provider.fields):
            right = self._right_condition(search_field)
            if right is None:
                continue
            alias = f"search_{number}"
            if not search_field.many:
                self.aliases[alias] = self._expression(search_field)
            self.fields.append((alias, search_field, right))

    @staticmethod
    def _expression(search_field):
        if search_field.prefix:
            return Folded(Concat(F(search_field.prefix), Value("-"), F(search_field.path), output_field=TextField()))
        return (FoldedPhone if search_field.phone else Folded)(search_field.path)

    def _sound_aliases(self):
        return {f"{alias}_sound": Sounding(field.path) for alias, field, _ in self.fields if field.person}

    def _right_condition(self, search_field):
        """Records whose departments allow this field; None if there are none."""
        if search_field.right is None:
            return Q()
        ids = self.access.right_ids(search_field.right)
        if ids is None:
            return Q()
        if not ids:
            return None
        in_scope = self.model._base_manager.filter(**{f"{self.provider.department_path}__in": ids})
        return Q(pk__in=in_scope.values("pk"))

    def _compare(self, alias, search_field, right, build):
        """``build(name)`` as a condition on the record, also across a to-many relation."""
        if not search_field.many:
            return right & build(alias)
        related = self.model._base_manager.alias(related_text=self._expression(search_field))
        return right & Q(pk__in=related.filter(build("related_text")).values("pk"))

    @staticmethod
    def _word_start(token):
        return lambda name: (
            Q(**{f"{name}__startswith": token})
            | Q(**{f"{name}__contains": f" {token}"})
            | Q(**{f"{name}__contains": f"-{token}"})
        )

    @staticmethod
    def _contains(token):
        return lambda name: Q(**{f"{name}__contains": token})

    def _any_field(self, token):
        conditions = []
        for alias, search_field, right in self.fields:
            if len(token) <= SHORT_TOKEN:
                if search_field.title or search_field.code:
                    conditions.append(self._compare(alias, search_field, right, self._word_start(token)))
                continue
            text = phone_token(token) if search_field.phone else token
            if len(text) > SHORT_TOKEN:
                conditions.append(self._compare(alias, search_field, right, self._contains(text)))
        return _any(conditions)

    def _sounding(self, token):
        """Names of persons with a word that starts like ``token`` sounds."""
        spoken = sound(token)
        if len(token) < SOUND_MIN_LENGTH or not token.isalpha() or len(spoken) <= SHORT_TOKEN:
            return []
        names = [(f"{alias}_sound", search_field, right) for alias, search_field, right in self.fields]
        starts = self._contains(f" {spoken}")
        return [self._compare(*entry, starts) for entry in names if entry[1].person]

    def _title(self, build):
        return _all(
            _any(self._compare(*entry, build(token)) for entry in self.fields if entry[1].title)
            for token in self.tokens
        )

    def exact_code(self):
        return _any(
            self._compare(*entry, lambda name: Q(**{name: self.code})) for entry in self.fields if entry[1].code
        )

    def with_code(self, queryset):
        score = Value(SCORE_CODE, output_field=IntegerField())
        return queryset.alias(**self.aliases).filter(self.exact_code()).annotate(search_score=score)

    def matching(self, queryset):
        code = self.exact_code()
        spelled = [self._any_field(token) for token in self.tokens]
        sounding = [self._sounding(token) for token in self.tokens]
        found = _all(_any([same, *alike]) for same, alike in zip(spelled, sounding, strict=True))
        # The default says "found by sound only"; without such names every hit is spelled like the query.
        other = [When(_all(spelled), then=Value(SCORE_OTHER))] if any(sounding) else []
        return (
            queryset.alias(**self.aliases, **self._sound_aliases())
            .filter(found | code)
            .annotate(
                search_score=Case(
                    When(code, then=Value(SCORE_CODE)),
                    When(self._title(self._word_start), then=Value(SCORE_WORD_START)),
                    When(self._title(self._contains), then=Value(SCORE_TITLE)),
                    *other,
                    default=Value(SCORE_SOUND if other else SCORE_OTHER),
                    output_field=IntegerField(),
                )
            )
        )

    def similar(self, queryset):
        """Titles with typing errors: every longer word has to resemble a word of the title."""
        words = [token for token in self.tokens if len(token) >= TYPO_MIN_LENGTH and token.isalpha()]
        titles = [alias for alias, search_field, _ in self.fields if search_field.title and not search_field.many]
        if not words or not titles:
            return None
        queryset = queryset.alias(**self.aliases)
        total = Value(0.0, output_field=FloatField())
        for number, word in enumerate(words):
            similarity = [WordSimilarity(Value(word), F(alias)) for alias in titles]
            best = Greatest(*similarity) if len(similarity) > 1 else similarity[0]
            swapped = _any(Q(**{f"{alias}__contains": other}) for alias in titles for other in swaps(word))
            best = Case(When(swapped, then=Value(1.0)), default=best, output_field=FloatField())
            name = f"similarity_{number}"
            queryset = queryset.alias(**{name: best}).filter(**{f"{name}__gte": TYPO_THRESHOLD})
            total = total + F(name)
        for token in self.tokens:
            if token not in words:
                queryset = queryset.filter(self._any_field(token))
        return queryset.annotate(search_score=total)


def _any(conditions):
    result = Q(pk__in=[])
    for condition in conditions:
        result |= condition
    return result


def _all(conditions):
    result = Q()
    for condition in conditions:
        result &= condition
    return result


def _scopes(provider, access):
    """Visible records of all departments, each marked with ``search_here`` for the current one."""
    records = provider.narrow(provider.model._default_manager.all(), access)
    here = Q(pk__in=access.visible(provider, access.department_id).values("pk"))
    if not access.has_other_departments:
        return records.filter(here).annotate(search_here=Value(True))
    everywhere = Q(pk__in=access.visible(provider, None).values("pk"))
    marked = Case(When(here, then=Value(True)), default=Value(False), output_field=BooleanField())
    return records.filter(here | everywhere).annotate(search_here=marked)


def _fetch(provider, access, queryset, limit):
    """The best hits here and elsewhere, each list with its own limit. Few hits need one query."""
    if queryset is None:
        return Hits(), Hits()
    order = ["-search_score", *provider.ordering(), "pk"]
    records = list(provider.with_related(queryset).order_by(*order)[: limit + 1])
    if len(records) > limit and access.has_other_departments:
        records = _best_of_both(provider, queryset, order, limit)
    here = [record for record in records if record.search_here]
    elsewhere = [record for record in records if not record.search_here]
    return Hits(here[:limit], len(here) > limit), Hits(elsewhere[:limit], len(elsewhere) > limit)


def _best_of_both(provider, queryset, order, limit):
    place = Window(RowNumber(), partition_by=["search_here"], order_by=order)
    best = queryset.annotate(search_place=place).filter(search_place__lte=limit + 1)
    return provider.with_related(best).order_by("search_place")


def _search_providers(selected, access, query, limit):
    """Per provider the hits here and elsewhere. Similar spellings only count if nothing matches at all."""
    matchers = [(_Matcher(provider, access, query), _scopes(provider, access)) for provider in selected]

    def run(build):
        return [_fetch(matcher.provider, access, build(matcher, records), limit) for matcher, records in matchers]

    found = run(_Matcher.matching)
    if any(hits.records for pair in found for hits in pair) or not trigram_available(connection):
        return found
    return run(_Matcher.similar)


def searchable_providers(access):
    return [provider for provider in providers() if access.module_enabled(provider) and provider.available(access)]


def result_data(provider, record, access, *, elsewhere):
    return {
        "kind": provider.kind,
        "module": provider.module,
        "id": record.pk,
        "title": provider.title(record),
        "subtitle": provider.subtitle(record, access),
        "icon": provider.icon,
        "to": provider.target(record),
        "exact_code": getattr(record, "search_score", 0) >= SCORE_CODE,
        "departments": [
            {"id": department.pk, "name": department.name, "color": department.color}
            for department in access.shown_departments(provider, record)
        ],
        "open_in": access.opening_context(provider, record) if elsewhere else None,
    }


def search(access, query, *, module="", kind="", limit=5):
    groups, others, others_have_more = [], [], False
    selected = [provider for provider in searchable_providers(access) if kind in ("", provider.kind)]
    found = _search_providers(selected, access, query, limit)
    for position, (provider, (here, elsewhere)) in enumerate(zip(selected, found, strict=True)):
        in_module = provider.module == module
        if here.records:
            best = here.records[0].search_score
            groups.append(
                (
                    (best < SCORE_CODE, not in_module, -best, position),
                    {
                        "kind": provider.kind,
                        "label": provider.label,
                        "current_module": in_module,
                        "has_more": here.has_more,
                        "results": [result_data(provider, r, access, elsewhere=False) for r in here.records],
                    },
                )
            )
        others_have_more |= elsewhere.has_more
        for record in elsewhere.records:
            score = record.search_score
            key = (score < SCORE_CODE, not in_module, -score, position)
            others.append((key, result_data(provider, record, access, elsewhere=True)))
    groups.sort(key=lambda entry: entry[0])
    others.sort(key=lambda entry: entry[0])
    return {
        "groups": [group for _, group in groups],
        "other_departments": {
            "has_more": others_have_more or len(others) > limit,
            "results": [result for _, result in others[:limit]],
        },
    }


def by_code(access, code, limit=20):
    """Visible records that carry exactly this code, those of the current department first."""
    here_found, elsewhere_found = [], []
    for provider in searchable_providers(access):
        if not any(field.code for field in provider.fields):
            continue
        matcher = _Matcher(provider, access, code)
        here, elsewhere = _fetch(provider, access, matcher.with_code(_scopes(provider, access)), limit)
        here_found += [result_data(provider, record, access, elsewhere=False) for record in here.records]
        elsewhere_found += [result_data(provider, record, access, elsewhere=True) for record in elsewhere.records]
    return (here_found + elsewhere_found)[:limit]


def _find(provider, pk, access):
    """The record and whether it lies outside the current department; None if it is not visible."""
    record = provider.with_related(_scopes(provider, access)).filter(pk=pk).first()
    return None if record is None else (record, not record.search_here)


def preview(access, provider, pk):
    found = _find(provider, pk, access) if provider.available(access) else None
    if found is None:
        return None
    record, elsewhere = found
    return {
        **result_data(provider, record, access, elsewhere=elsewhere),
        "label": provider.label,
        "facts": [{"label": label, "value": str(value)} for label, value in provider.facts(record, access) if value],
        "actions": provider.actions(record, access),
    }


def recent(access, references):
    """Fresh titles for remembered records; whatever is no longer visible is left out."""
    allowed = {provider.kind: provider for provider in searchable_providers(access)}
    results = []
    for reference in references:
        provider = allowed.get(reference["kind"])
        found = provider and _find(provider, reference["id"], access)
        if found:
            results.append(result_data(provider, found[0], access, elsewhere=found[1]))
    return results
