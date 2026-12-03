#!/usr/bin/env python3
"""Fail a PR that raises the minimum Home Assistant version without a
breaking-change marker.

Raising hacs.json "homeassistant" drops users (HACS won't install the
release on an older Home Assistant), so it must ship as a major release.
release-please only does that when a commit is marked breaking: a
``type(scope)!:`` header or a ``BREAKING CHANGE:`` footer.

manifest.json "requirements" floors (``name>=X`` / ``==X`` / ``~=X``) are
compared too, but a raise there only warns: Home Assistant installs the
newer library itself, so it drops users only if the library conflicts with
Home Assistant's package constraints or needs a newer Python. Decide, and
mark the PR breaking if it does.

Usage: scripts/check_floor_semver.py <base-ref>   (e.g. origin/main)
Needs full history (actions/checkout fetch-depth: 0). Stdlib only.
"""

from __future__ import annotations

import glob
import json
import re
import subprocess
import sys

REQ_RE = re.compile(
    r"^\s*([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?\s*(>=|==|~=)\s*([0-9][^,;\s]*)"
)
BREAKING_HEADER_RE = re.compile(r"^[a-zA-Z]+(\([^)]*\))?!:")
BREAKING_FOOTER_RE = re.compile(r"^BREAKING[ -]CHANGE:", re.MULTILINE)
HA_KEY = "Home Assistant (hacs.json)"


def git(*args: str) -> str:
    # Fixed git subcommands; the only external input is the base ref from CI.
    return subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def read_json(ref: str | None, path: str) -> dict:
    if ref is None:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    try:
        return json.loads(git("show", f"{ref}:{path}"))
    except subprocess.CalledProcessError:
        return {}  # file did not exist at the base


def version_key(version: str) -> tuple[int, ...]:
    """Numeric release segments: '2025.12.0' -> (2025, 12); '1.15.0b1' -> (1, 15)."""
    parts = []
    for part in version.split("."):
        match = re.match(r"\d+", part)
        if not match:
            break
        parts.append(int(match.group()))
    while parts and parts[-1] == 0:
        parts.pop()  # 2025.12 == 2025.12.0
    return tuple(parts)


def floors(ref: str | None) -> dict[str, str]:
    """Map of 'what' -> minimum version at the given ref (None = working tree)."""
    result: dict[str, str] = {}
    ha = read_json(ref, "hacs.json").get("homeassistant")
    if ha:
        result[HA_KEY] = str(ha)
    for manifest in sorted(glob.glob("custom_components/*/manifest.json")):
        for req in read_json(ref, manifest).get("requirements", []):
            match = REQ_RE.match(req)
            if match:
                name = match.group(1).lower().replace("_", "-")
                result[f"{name} ({manifest})"] = match.group(3)
    return result


def breaking_commits(base: str) -> list[str]:
    """Headers of the commits in base..HEAD that are marked breaking."""
    log = git("log", "--format=%B%x00", f"{base}..HEAD")
    return [
        m.strip().splitlines()[0]
        for m in log.split("\x00")
        if m.strip()
        and (BREAKING_HEADER_RE.match(m.strip()) or BREAKING_FOOTER_RE.search(m))
    ]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    base = sys.argv[1]
    before, after = floors(base), floors(None)
    raised = {
        what: f"{before[what]} -> {new}"
        for what, new in after.items()
        if what in before and version_key(new) > version_key(before[what])
    }
    if not raised:
        print("No minimum version was raised; no breaking marker needed.")
        return 0

    breaking = breaking_commits(base)
    for what, change in raised.items():
        print(f"Minimum raised: {what}: {change}")
    if breaking:
        print("Marked breaking by:")
        for header in breaking:
            print(f"  - {header}")
        print("OK: release-please will make this a major release.")
        return 0

    for what, change in raised.items():
        if what != HA_KEY:
            # GitHub Actions annotation; plain text elsewhere.
            print(
                f"::warning::{what} floor raised ({change}). If Home Assistant "
                "can't install it on the minimum HA (package constraints, Python), "
                "mark the PR breaking."
            )
    if HA_KEY not in raised:
        return 0

    print(
        "::error::The minimum Home Assistant version was raised, which drops users,"
        " so it must be released as a major version.\n"
        "Mark a commit in this PR as breaking, e.g.\n"
        "  fix!: require Home Assistant 2025.12.0 or later\n"
        "or add a footer line:\n"
        "  BREAKING CHANGE: Requires Home Assistant 2025.12.0 or later.\n"
        "See CONTRIBUTING.md (platform support policy)."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
