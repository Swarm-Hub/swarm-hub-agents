#!/usr/bin/env python3
"""The architect pass lease: any number of architect sessions, one scheduling passes.

``ops.architect_pass_lease`` holds one row per workspace: the holder, its heartbeat and a TTL of
twice the pass cadence (``references/pass-lease.md`` is the table and function contract). A session
claims with ``ops.architect_pass_lease_claim`` before it schedules and at the start of every pass;
the claim renews the holder's own lease, takes an expired or released one, and otherwise returns
the live holder. This script builds the statements and reads the answer; the session runs them on
its Supabase query path, so the script itself needs no credential and makes no call.

  start --argument A --seat S --workspace W --cron C
                                                the session start: a holder id and the claim, or the
                                                interactive-mode line (no id, no SQL) when A asks for it
  holder --seat <seat>                          a fresh holder id for this session
  ttl --cron "<expr>"                           the lease TTL in seconds for that schedule
  claim-sql --workspace W --holder H --cron C   the claim statement
  release-sql --workspace W --holder H          the release statement (at handover)
  verdict --holder H [file]                     read the claim's response (stdin by default)

``verdict`` prints one line and exits 0 when the session may schedule passes (``holding``, or
``lease not deployed``) and 3 when it may not (``interactive only: …``, ``lease refused``,
``lease unreadable``). ``start`` exits 3 in interactive mode, which never claims.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import socket
import sys
from pathlib import Path

CLAIM_FN = "ops.architect_pass_lease_claim"
RELEASE_FN = "ops.architect_pass_lease_release"
DEFAULT_CADENCE_MIN = 60
DAY_MIN = 24 * 60
SAFE_RE = re.compile(r"^[A-Za-z0-9@#._:/-]{1,128}$")
# Only a missing lease reads as "not deployed": undefined function, undefined table, invalid schema.
NOT_DEPLOYED_CODES = {"42883", "42P01", "3F000"}
NOT_DEPLOYED_RE = re.compile(r"architect_pass_lease\S*\s.*does not exist", re.I | re.S)
# The lease is deployed but this query path cannot run the claim (a read-only transaction refuses
# the claim's insert even inside a SECURITY DEFINER function; a missing grant): fail closed.
REFUSED_CODES = {"25006", "42501"}
REFUSED_RE = re.compile(r"read-only transaction|permission denied", re.I)
INTERACTIVE_ARGS = {"interactive", "--interactive", "--no-schedule"}
INTERACTIVE_LINE = "interactive mode: no pass lease taken, nothing scheduled, interactive ledger rows only"
EXIT_SCHEDULE, EXIT_INTERACTIVE = 0, 3


class LeaseError(ValueError):
    pass


def _field(spec: str, lo: int, hi: int) -> set[int]:
    """One cron field: ``*``, ``*/n``, ``a``, ``a-b``, ``a-b/n`` and comma lists of them."""
    out: set[int] = set()
    for part in spec.split(","):
        rng, _, step = part.partition("/")
        if rng == "*":
            a, b = lo, hi
        elif "-" in rng:
            a, b = (int(x) for x in rng.split("-", 1))
        else:
            a = b = int(rng)
        n = int(step) if step else 1
        if not (lo <= a <= b <= hi) or n < 1:
            raise LeaseError(f"cron field {spec!r} is out of range {lo}-{hi}")
        out.update(range(a, b + 1, n))
    return out


def cadence_minutes(cron: str) -> int:
    """The longest gap, in minutes, between two consecutive fires of ``cron`` over a day, so the
    holder's own schedule never lets its lease lapse between passes (the evening stretch
    included). A schedule that fires on some days only counts as daily. An expression this
    reader cannot parse falls back to hourly."""
    fields = cron.split()
    if len(fields) != 5:
        return DEFAULT_CADENCE_MIN
    try:
        minutes, hours = _field(fields[0], 0, 59), _field(fields[1], 0, 23)
    except (LeaseError, ValueError):
        return DEFAULT_CADENCE_MIN
    if any(f != "*" for f in fields[2:]):
        return DAY_MIN
    fires = sorted(h * 60 + m for h in hours for m in minutes)
    if len(fires) == 1:
        return DAY_MIN
    gaps = [b - a for a, b in zip(fires, fires[1:])] + [fires[0] + DAY_MIN - fires[-1]]
    return max(gaps)


def ttl_seconds(cron: str) -> int:
    """TTL = 2 × the pass cadence: a holder that misses two passes in a row has lost the lease."""
    return 2 * cadence_minutes(cron) * 60


def new_holder(seat: str) -> str:
    """``<seat>@<host>#<random>``: who holds it, where, and which session (two on one box differ)."""
    host = socket.gethostname().split(".")[0] or "host"
    return _safe(f"{seat}@{host}#{secrets.token_hex(3)}", "holder")


def _safe(value: str, what: str) -> str:
    if not SAFE_RE.match(value):
        raise LeaseError(f"{what} {value!r} must match {SAFE_RE.pattern}")
    return value


def claim_sql(workspace: str, holder: str, cron: str) -> str:
    return (
        f"select holder, acquired_at, heartbeat_at, expires_at, held from {CLAIM_FN}("
        f"'{_safe(workspace, 'workspace')}', '{_safe(holder, 'holder')}', {ttl_seconds(cron)});"
    )


def release_sql(workspace: str, holder: str) -> str:
    return f"select {RELEASE_FN}('{_safe(workspace, 'workspace')}', '{_safe(holder, 'holder')}');"


def interactive_requested(argument: str) -> bool:
    """``/factory-architect interactive`` (or ``--no-schedule``): a session that never takes the
    lease, whether or not it is free."""
    return any(tok.lower() in INTERACTIVE_ARGS for tok in argument.split())


def start(argument: str, seat: str, workspace: str, cron: str) -> tuple[int, list[str]]:
    """The session start. Interactive mode returns the announcement line alone: no holder id and no
    claim, so nothing can reach the lease. Otherwise the holder id and the claim to run."""
    if interactive_requested(argument):
        return EXIT_INTERACTIVE, [INTERACTIVE_LINE]
    holder = new_holder(seat)
    return EXIT_SCHEDULE, [f"holder: {holder}", claim_sql(workspace, holder, cron)]


def _rows(payload: object) -> list | None:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("rows", "result", "data"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return None


def verdict(response: str, holder: str) -> tuple[int, str]:
    """Read the claim's raw response: the query endpoint's JSON rows, or its error."""
    text = response.strip()
    try:
        payload = json.loads(text) if text else None
    except json.JSONDecodeError:
        payload = None
    rows = _rows(payload)
    if rows is None:
        code = str(payload.get("code", "")) if isinstance(payload, dict) else ""
        reason = (payload.get("message") if isinstance(payload, dict) else None) or text
        reason = " ".join(str(reason).split())[:160]
        if code in NOT_DEPLOYED_CODES or NOT_DEPLOYED_RE.search(text):
            return EXIT_SCHEDULE, f"lease not deployed ({reason}): scheduling without a lease"
        if code in REFUSED_CODES or REFUSED_RE.search(text):
            return EXIT_INTERACTIVE, f"lease refused ({reason}): the lease exists but this query path cannot claim it; interactive only, tell the owner"
        return EXIT_INTERACTIVE, f"lease unreadable ({' '.join(text.split())[:160] or 'empty response'}): interactive only until a claim reads"
    if len(rows) != 1 or not isinstance(rows[0], dict) or "holder" not in rows[0]:
        return EXIT_INTERACTIVE, f"lease unreadable ({len(rows)} rows): interactive only until a claim reads"
    row = rows[0]
    if row["holder"] == holder and row.get("held") in (True, "t", "true"):
        return EXIT_SCHEDULE, f"holding the pass lease until {row.get('expires_at')}"
    return EXIT_INTERACTIVE, f"interactive only: another session holds the pass lease ({row['holder']})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("start")
    st.add_argument("--argument", default="")
    st.add_argument("--seat", required=True)
    st.add_argument("--workspace", required=True)
    st.add_argument("--cron", required=True)
    h = sub.add_parser("holder")
    h.add_argument("--seat", required=True)
    t = sub.add_parser("ttl")
    t.add_argument("--cron", required=True)
    c = sub.add_parser("claim-sql")
    c.add_argument("--workspace", required=True)
    c.add_argument("--holder", required=True)
    c.add_argument("--cron", required=True)
    r = sub.add_parser("release-sql")
    r.add_argument("--workspace", required=True)
    r.add_argument("--holder", required=True)
    v = sub.add_parser("verdict")
    v.add_argument("--holder", required=True)
    v.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "start":
            code, lines = start(args.argument, args.seat, args.workspace, args.cron)
            print("\n".join(lines))
            return code
        if args.cmd == "holder":
            print(new_holder(args.seat))
        elif args.cmd == "ttl":
            print(ttl_seconds(args.cron))
        elif args.cmd == "claim-sql":
            print(claim_sql(args.workspace, args.holder, args.cron))
        elif args.cmd == "release-sql":
            print(release_sql(args.workspace, args.holder))
        else:
            text = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
            code, line = verdict(text, args.holder)
            print(line)
            return code
    except LeaseError as exc:
        print(f"pass_lease: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
