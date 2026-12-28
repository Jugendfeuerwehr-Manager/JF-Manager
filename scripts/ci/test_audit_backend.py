import unittest

from audit_backend import EXCEPTIONS_FILE, evaluate, load_exceptions

ENTRY = {"id": "CVE-1", "package": "pillow", "added": "2026-12-23", "reason": "Unused."}


def dependency(*, name="pillow", fixes=(), vulnerable=True):
    finding = {"id": "GHSA-1", "aliases": ["CVE-1"], "fix_versions": list(fixes)}
    return {"name": name, "version": "13.0.0", "vulns": [finding] if vulnerable else []}


def still_affected(_package):
    return "13.0.0", {"GHSA-1", "CVE-1"}


class EvaluateTests(unittest.TestCase):
    def check(self, dependencies, exceptions=(ENTRY,), latest=still_affected):
        return evaluate(dependencies, list(exceptions), latest)

    def test_accepts_a_documented_finding_without_a_fix(self):
        errors, accepted = self.check([dependency()])
        self.assertEqual(errors, [])
        self.assertEqual(len(accepted), 1)

    def test_rejects_a_finding_without_an_exception(self):
        self.assertEqual(len(self.check([dependency()], exceptions=())[0]), 1)

    def test_exception_does_not_cover_another_package(self):
        errors, accepted = self.check([dependency(), dependency(name="other")])
        self.assertEqual(len(errors), 1)
        self.assertIn("other 13.0.0", errors[0])
        self.assertEqual(len(accepted), 1)

    def test_fails_once_the_advisory_names_a_fix(self):
        errors, accepted = self.check([dependency(fixes=["13.0.1"])])
        self.assertIn("fixed in 13.0.1", errors[0])
        self.assertEqual(accepted, [])

    def test_fails_once_a_newer_release_is_not_affected(self):
        errors, _ = self.check([dependency()], latest=lambda _package: ("13.0.1", set()))
        self.assertIn("does not affect 13.0.1", errors[0])

    def test_accepts_while_a_newer_release_is_still_affected(self):
        errors, _ = self.check([dependency()], latest=lambda _package: ("13.0.1", {"CVE-1"}))
        self.assertEqual(errors, [])

    def test_fails_when_the_exception_is_obsolete(self):
        errors, _ = self.check([dependency(vulnerable=False)])
        self.assertIn("no longer reported", errors[0])

    def test_fails_when_a_dependency_was_skipped(self):
        errors, _ = self.check([{"name": "x", "skip_reason": "not found"}], exceptions=())
        self.assertIn("could not be audited", errors[0])

    def test_shipped_exceptions_are_complete(self):
        load_exceptions(EXCEPTIONS_FILE)


if __name__ == "__main__":
    unittest.main()
