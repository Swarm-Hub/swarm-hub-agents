#!/usr/bin/env python3
"""Resolve the factory-architect skill's workgroup bindings.

The skill text names no workgroup: every repo, doc path, card, project, bank and owner is a
``FACTORY_ARCHITECT_*`` binding. A binding comes from the environment, else from the workgroup's
bindings file (plain ``KEY=value`` lines, ``#`` comments, no secrets, no rule text); the
environment wins. The file is the one ``FACTORY_ARCHITECT_BINDINGS`` names, else ``bindings.env`` in
the docs folder (``FACTORY_ARCHITECT_DOCS_DIR``, default ``docs/architect``) of the checkout the
session runs in, so the owner who starts in the docs repo needs no environment at all. The skill
ships no workgroup's file: ``bindings/example.env`` is a template to copy into the docs repo.
Defaults fill the optional ones.

The skill was ``code-architect`` until 0.2.0: every ``CODE_ARCHITECT_*`` name (environment, file
and ``${...}`` reference) is still read as an alias for one release; the new name wins.

``python3 scripts/bindings.py check`` prints every value, or names each missing required binding
and exits 1. ``python3 scripts/bindings.py render <file>`` prints the file with every
``${FACTORY_ARCHITECT_*}`` reference filled in (exit 1 when one stays unresolved). Stdlib only.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

PREFIX = "FACTORY_ARCHITECT_"
OLD_PREFIX = "CODE_ARCHITECT_"  # alias for one release (0.2.x)
FILE_VAR = PREFIX + "BINDINGS"
DEFAULT_DOCS_DIR = "docs/architect"
BINDINGS_FILE = "bindings.env"
# Retired names: CHANNEL and SKILL_PATH fed Step 0's channel read, gone now that every portal serves
# `get` kind `release`. A workgroup's bindings file may still carry them: read and dropped, never an error.
RETIRED = ("CHANNEL", "SKILL_PATH")
REQUIRED = (
    "WORKGROUP",
    "OWNER",
    "DOCS_REPO",
    "DOCS_DIR",
    "REPOS",
    "LINEAR_TEAM",
    "HANDOVER_CARD",
    "SUPABASE_PROJECT",
    "MEMORY_BANK",
    "TIMEZONE",
)
OPTIONAL = ("AGENTS_REPO", "ENTRY_DOC", "TEAM_TAG", "PASS_CRON", "SSH_HOSTS", "RULERS", "FACTORY")
NAMES = REQUIRED + OPTIONAL
REF_RE = re.compile(r"\$\{(?:" + PREFIX + "|" + OLD_PREFIX + r")([A-Z_]+)\}")


class BindingError(ValueError):
    pass


def _strip_prefix(key: str) -> str:
    for prefix in (PREFIX, OLD_PREFIX):
        if key.startswith(prefix):
            return key[len(prefix):]
    return key


def parse_file(text: str) -> dict[str, str]:
    """``KEY=value`` lines (either prefix optional); blank and ``#`` lines skipped."""
    out: dict[str, str] = {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        key = _strip_prefix(key.strip().removeprefix("export ").strip())
        if sep and key in RETIRED:
            continue
        if not sep or key not in NAMES:
            raise BindingError(f"line {n}: expected <name>=<value> with a name from {', '.join(NAMES)}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key] = value
    return out


def git_toplevel(cwd: Path | None = None) -> Path | None:
    """The root of the git checkout at ``cwd``, or None."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return Path(out) if out else None


def discover(env: dict[str, str], root: Path | None) -> Path | None:
    """``bindings.env`` in the docs folder of the checkout at ``root``, or None."""
    if root is None:
        return None
    docs_dir = env.get(PREFIX + "DOCS_DIR") or env.get(OLD_PREFIX + "DOCS_DIR") or DEFAULT_DOCS_DIR
    path = root / docs_dir / BINDINGS_FILE
    return path if path.is_file() else None


def bindings_file(env: dict[str, str], root: Path | None = None) -> Path | None:
    path = env.get(FILE_VAR) or env.get(OLD_PREFIX + "BINDINGS")
    return Path(path) if path else discover(env, root)


def resolve(env: dict[str, str], root: Path | None = None) -> tuple[dict[str, str], list[str]]:
    """The bindings and the missing required names. The environment wins over the file, and a
    ``FACTORY_ARCHITECT_*`` variable over its ``CODE_ARCHITECT_*`` alias. ``root`` is the
    session checkout, used only to find the docs repo's bindings file when none is named."""
    values: dict[str, str] = {}
    path = bindings_file(env, root)
    if path:
        values.update({k: v for k, v in parse_file(path.read_text(encoding="utf-8")).items() if v})
    for name in NAMES:
        value = env.get(PREFIX + name) or env.get(OLD_PREFIX + name)
        if value:
            values[name] = value
    if values.get("MEMORY_BANK"):
        values.setdefault("TEAM_TAG", f"team:{values['MEMORY_BANK']}")
    values.setdefault("PASS_CRON", "7 * * * *")
    values.setdefault("ENTRY_DOC", "")
    values.setdefault("SSH_HOSTS", "")
    values.setdefault("RULERS", "")
    # Unbound: the pass's flow health read keeps every factory row it returns (SKILL.md's pass prompt).
    values.setdefault("FACTORY", "")
    missing = [n for n in REQUIRED if not values.get(n)]
    return values, missing


def render(text: str, values: dict[str, str]) -> tuple[str, list[str]]:
    """Fill every ``${FACTORY_ARCHITECT_<NAME>}`` (or its old alias); return the text and the
    names left unresolved."""
    unresolved: list[str] = []

    def sub(m: re.Match) -> str:
        name = m.group(1)
        if name in values and (values[name] or name in OPTIONAL):
            return values[name]
        unresolved.append(name)
        return m.group(0)

    return REF_RE.sub(sub, text), sorted(set(unresolved))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="print every binding, or name the missing ones")
    r = sub.add_parser("render", help="print a file with the bindings filled in")
    r.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    env = dict(os.environ)
    try:
        root = git_toplevel()
        values, missing = resolve(env, root)
        source = bindings_file(env, root)
    except (BindingError, OSError) as exc:
        print(f"bindings: {exc}", file=sys.stderr)
        return 1
    if args.cmd == "check":
        print(f"# bindings file: {source or 'none (environment only)'}")
        for name in NAMES:
            print(f"{PREFIX}{name}={values.get(name, '')}")
        if missing:
            print("bindings: missing " + ", ".join(PREFIX + n for n in missing), file=sys.stderr)
            return 1
        return 0
    text, unresolved = render(args.file.read_text(encoding="utf-8"), values)
    sys.stdout.write(text)
    if unresolved:
        print("bindings: unresolved " + ", ".join(PREFIX + n for n in unresolved), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
