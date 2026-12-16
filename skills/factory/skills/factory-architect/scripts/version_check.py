#!/usr/bin/env python3
"""Step 0 of factory-architect: compare the running version with the one the person's ring resolves to.

``python3 scripts/version_check.py --channel ring --running 0.11.1 [--file <path>|-]`` reads the
``get`` kind ``release`` answer the session fetched (stdin or a file): an object with ``version``
(what the person's ring resolves to) and ``ring``; compared by number, not by text. An answer with
a ``plugins`` list takes the ``factory`` entry's ``version`` from it; an empty list (the ring
registry holds no skill versions) or one without ``factory`` is UNVERIFIED.
Behind stops (exit 1), ahead of the ring carries on (exit 0), unreadable is exit 3. A read that
failed is passed as ``--unreadable "<reason>"`` with no file. ``--channel`` keeps its one value,
``ring``, so every start-up-check command line stays as written.
Fail-open on purpose: UNVERIFIED lets the session carry on; only behind stops it. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
PLUGIN = "factory"


def _tuple(version: str) -> tuple[int, int, int]:
    a, b, c = version.split(".")
    return int(a), int(b), int(c)


def ring_report(running: str, text: str | None, unreadable: str = "") -> tuple[int, str]:
    """The start-up line for ``get`` kind ``release`` (references/startup-check.md): 0 latest or ahead, 1 behind, 3 UNVERIFIED."""
    name = f"factory {running}"
    if text is None or not text.strip():
        return 3, f"{name} — UNVERIFIED ({unreadable or 'the release was not read'})"
    try:
        doc = json.loads(text)
        if not isinstance(doc, dict):
            raise ValueError("not a JSON object")
        error = doc.get("error")
        if isinstance(error, str) and error.strip():
            # An older portal answers an unknown kind with an error: that is the real reason.
            raise ValueError(f"the portal said: {error.strip()}")
        version, ring = doc.get("version"), doc.get("ring")
        plugins = doc.get("plugins")
        if isinstance(plugins, list):
            # The registry's skill versions for the ring. An empty list is a registry
            # that holds none, never "current": the version is unknown, so it is UNVERIFIED.
            if not plugins:
                raise ValueError("the ring registry holds no skill versions")
            mine = [p for p in plugins if isinstance(p, dict) and PLUGIN in
                    (p.get("name"), p.get("plugin"), p.get("artifact"), p.get("skill"))]
            if not mine:
                raise ValueError(f"the ring registry holds no {PLUGIN} version for ring {ring or 'unknown'}")
            version = mine[0].get("version")
        if not isinstance(version, str) or not VERSION_RE.match(version):
            raise ValueError("no valid version in the release")
        if not isinstance(ring, str) or not ring.strip():
            raise ValueError("no ring in the release")
    except (json.JSONDecodeError, ValueError) as exc:
        return 3, f"{name} — UNVERIFIED ({getattr(exc, 'msg', exc)})"
    if not VERSION_RE.match(running):
        return 3, f"{name} — UNVERIFIED (running version is not x.y.z)"
    if _tuple(running) < _tuple(version):
        return 1, f"⚠ factory is behind your ring: running {running}, {ring} has {version}"
    if _tuple(running) > _tuple(version):
        return 0, f"{name} — ahead of your ring ({ring} has {version}); carrying on"
    return 0, f"{name} — latest for your ring ({ring}) ✓"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--channel", choices=("ring",), required=True)
    ap.add_argument("--running", required=True)
    ap.add_argument("--file", help="the fetched document, or - for stdin")
    ap.add_argument("--unreadable", default="")
    a = ap.parse_args(argv)
    text = None
    if a.file:
        try:
            text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
        except OSError as exc:
            a.unreadable = a.unreadable or exc.__class__.__name__
    code, line = ring_report(a.running, text, a.unreadable)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
