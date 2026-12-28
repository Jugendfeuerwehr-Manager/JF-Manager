"""Trigram indexes for all registered search fields, created after ``migrate``.

They only make the search faster and typing errors findable. If the database
user may not create the extension, the search keeps working with plain
substrings, so a failure here is logged and never stops an update.
"""

import logging

from django.db import DatabaseError, connections, transaction

from search.providers import providers
from search.text import Folded, FoldedPhone, Sounding

logger = logging.getLogger(__name__)

_available = False


def trigram_available(connection):
    """Whether pg_trgm is installed; only a positive answer is remembered."""
    global _available
    if connection.vendor != "postgresql":
        return False
    if not _available:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")
            _available = cursor.fetchone() is not None
    return _available


def _owner(model, path):
    """Model and column behind ``path``: ``category__name`` belongs to the category table."""
    *relations, column = path.split("__")
    for name in relations:
        model = model._meta.get_field(name).related_model
    return model, column


def index_statements(using):
    connection = connections[using]
    statements = {}
    for provider in providers():
        for field in provider.fields:
            if field.prefix:  # spans two tables; the number itself has its own field and index
                continue
            model, column = _owner(provider.model, field.path)
            queryset = model._default_manager.using(using).order_by()
            table = model._meta.db_table
            name = f"search_{table}_{column}"
            expressions = {name: (FoldedPhone if field.phone else Folded)(column)}
            if field.person:
                expressions[f"{name}_sound"] = Sounding(column)
            for index, expression in expressions.items():
                compiler = queryset.query.get_compiler(using)
                sql, params = compiler.compile(expression.resolve_expression(queryset.query))
                index = index[:63].lower()
                statements[index] = (
                    f"CREATE INDEX IF NOT EXISTS {connection.ops.quote_name(index)} "
                    f"ON {connection.ops.quote_name(table)} USING gin (({sql}) gin_trgm_ops)",
                    params,
                )
    return statements


def create_indexes_after_migration(sender, using="default", **kwargs):
    connection = connections[using]
    if connection.vendor != "postgresql":
        return
    try:
        with transaction.atomic(using=using), connection.cursor() as cursor:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    except DatabaseError as error:
        logger.warning("pg_trgm is not available, the search will not tolerate typing errors: %s", error)
        return
    for name, (sql, params) in index_statements(using).items():
        try:
            with transaction.atomic(using=using), connection.cursor() as cursor:
                cursor.execute(sql, params)
        except DatabaseError as error:
            logger.warning("Search index %s was not created: %s", name, error)
