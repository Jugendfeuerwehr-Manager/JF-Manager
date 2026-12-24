"""Keep cached authentication attempts and preferences isolated between tests
and let the plain-HTTP test client reach views."""

from unittest import TextTestResult

from django.conf import settings
from django.core.cache import cache
from django.test.runner import DiscoverRunner


def module_preferences():
    """The switches of the preview modules, which ship switched off."""
    from dynamic_preferences.registries import global_preferences_registry

    from settings_manager.modules import BY_KEY, SECTION

    return [entry for key, entry in global_preferences_registry[SECTION].items() if BY_KEY[key].preview]


def switch_modules_on():
    """Tests of a preview module should not have to switch it on first; returns the shipped defaults.

    The shipped defaults themselves are covered by ``settings_manager.test_modules``.
    """
    shipped = {preference: preference.default for preference in module_preferences()}
    for preference in shipped:
        preference.default = True
    return shipped


def restore_modules(shipped):
    for preference, default in shipped.items():
        preference.default = default


class CacheIsolatedResult(TextTestResult):
    def startTest(self, test):
        cache.clear()
        super().startTest(test)


class CacheIsolatedRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        # The test client speaks plain HTTP; redirect behaviour has its own tests.
        settings.SECURE_SSL_REDIRECT = False
        # Unit fixtures control their own catalog. Installation itself is tested
        # explicitly with ROLE_SEED_ON_MIGRATE enabled, including post_migrate.
        self._role_seed_on_migrate = getattr(settings, "ROLE_SEED_ON_MIGRATE", True)
        settings.ROLE_SEED_ON_MIGRATE = False
        self._module_defaults = switch_modules_on()

    def teardown_test_environment(self, **kwargs):
        restore_modules(self._module_defaults)
        settings.ROLE_SEED_ON_MIGRATE = self._role_seed_on_migrate
        super().teardown_test_environment(**kwargs)

    def get_resultclass(self):
        return super().get_resultclass() or CacheIsolatedResult
