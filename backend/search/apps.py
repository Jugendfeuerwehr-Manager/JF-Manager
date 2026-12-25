from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.db.models.signals import post_migrate
from django.utils.module_loading import autodiscover_modules


class SearchConfig(AppConfig):
    name = "search"
    verbose_name = "Suche"

    def ready(self):
        from search.indexes import create_indexes_after_migration
        from search.text import register_sqlite_function

        # Every app describes its searchable data in ``<app>/search.py``.
        autodiscover_modules("search")
        post_migrate.connect(create_indexes_after_migration, sender=self, dispatch_uid="search.indexes")
        connection_created.connect(register_sqlite_function, dispatch_uid="search.sqlite")
