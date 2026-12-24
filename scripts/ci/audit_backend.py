#!/usr/bin/env python3
"""Audit pinned Python requirements and keep the documented exceptions honest.

Runs pip-audit and fails on every finding that has no entry in
audit-exceptions.toml. An entry also fails the audit once it is no longer
needed: a fixed release exists, or the pinned version is not affected any more.

Usage: audit_backend.py REQUIREMENTS_FILE
"""

import json
import subprocess
import sys
import tomllib
import urllib.request
from pathlib import Path

EXCEPTIONS_FILE = Path(__file__).with_name("audit-exceptions.toml")
REQUIRED_FIELDS = ("id", "package", "added", "reason")


def load_exceptions(path):
    entries = tomllib.loads(path.read_text(encoding="utf-8")).get("exception", [])
    for entry in entries:
        missing = [field for field in REQUIRED_FIELDS if not entry.get(field)]
        if missing:
            raise ValueError(f"Audit exception {entry.get('id', '?')} lacks: {', '.join(missing)}")
    return entries


def run_pip_audit(requirements):
    """Return the audited dependencies; exit code 1 only means "findings"."""
    result = subprocess.run(
        ["pip-audit", "--requirement", requirements, "--no-deps", "--disable-pip", "--strict", "--format", "json"],
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 1) or not result.stdout.strip():
        raise RuntimeError(f"pip-audit failed with exit code {result.returncode}")
    return json.loads(result.stdout)["dependencies"]


def fetch_latest_release(package):
    """Return the newest release on PyPI and the ids of its known vulnerabilities."""
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/json", timeout=30) as response:
        data = json.load(response)
    ids = set()
    for vulnerability in data["vulnerabilities"]:
        if vulnerability.get("withdrawn"):
            continue
        ids |= {vulnerability["id"], *vulnerability["aliases"]}
    return data["info"]["version"], ids


def evaluate(dependencies, exceptions, latest_release):
    """Return (errors, accepted) as lists of messages."""
    errors, accepted, used = [], [], set()
    for dependency in dependencies:
        name, version = dependency["name"], dependency.get("version")
        if "skip_reason" in dependency:
            errors.append(f"{name} could not be audited: {dependency['skip_reason']}")
            continue
        for finding in dependency["vulns"]:
            ids = {finding["id"], *finding["aliases"]}
            label = f"{name} {version}: {finding['id']}"
            entry = next((e for e in exceptions if e["package"] == name and e["id"] in ids), None)
            if entry is None:
                fixes = ", ".join(finding["fix_versions"]) or "none published"
                errors.append(f"{label} (fixed in: {fixes})")
                continue
            used.add(entry["id"])
            if finding["fix_versions"]:
                fixes = ", ".join(finding["fix_versions"])
                errors.append(f"{label} is fixed in {fixes}. Update {name} and remove the exception.")
                continue
            # Advisories do not always name the fixed version, so ask for the newest release too.
            latest, latest_ids = latest_release(name)
            if latest != version and not ids & latest_ids:
                errors.append(f"{label} does not affect {latest}. Update {name} and remove the exception.")
                continue
            accepted.append(f"{label} accepted since {entry['added']}, no fix published yet: {entry['reason']}")
    for entry in exceptions:
        if entry["id"] not in used:
            errors.append(f"{entry['package']}: {entry['id']} is no longer reported. Remove the exception.")
    return errors, accepted


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    errors, accepted = evaluate(run_pip_audit(sys.argv[1]), load_exceptions(EXCEPTIONS_FILE), fetch_latest_release)
    for message in accepted:
        print(f"::warning title=Audit exception::{message}")
    for message in errors:
        print(f"::error title=Dependency audit::{message}")
    if errors:
        sys.exit(1)
    print("Backend audit passed.")


if __name__ == "__main__":
    main()
