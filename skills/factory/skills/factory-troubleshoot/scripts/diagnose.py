#!/usr/bin/env python3
"""factory-troubleshoot (SWC-7785): turn a snapshot of one stuck subject (a card, a PR, a seat or a
rail) into one diagnosis: the one party it waits on, the evidence, and the narrow fix with the
authority it needs.

The agent gathers the snapshot through the platform MCP's reads (the SKILL.md's Reads table), writes
it to a scratch file, then runs ``diagnose``. Stdlib only, so it runs wherever the skill is copied. The
SKILL.md rules are the spec; an agent without code execution writes the same diagnosis by hand.

Snapshot (``--snapshot <file>`` or stdin)::

    {"generated_at": "2026-10-10T13:45:00Z",
     "subject": {"kind": "card", "id": "ACME-42"},        # kind: card | pr | seat | rail
     "card": {"id": "ACME-42", "title": "...", "state": "In Review", "state_type": "started",
              "delegate": "bob", "labels": [], "updated_at": "...", "blocked_by": [],
              "comments": [{"at": "...", "author": "...", "body": "..."}]},
     "prs": [{"repo": "acme/web", "number": 311, "title": "...", "state": "open", "draft": false,
              "head_sha": "3f2a1c0", "checks": "green", "labels": [], "review_requests": [],
              "ready_at": "...", "updated_at": "...", "merged_at": null,
              "verdicts": [{"at": "...", "verdict": "REWORK", "head_sha": "9e8d7c6", "reviewer": "carol"}]}],
     "seats": [{"name": "bob", "status": "capped", "quota_5h": 100, "quota_week": 60}],
     "rail_events": [{"at": "...", "rail": "review-dispatch", "outcome": "error", "message": "..."}],
     "overlaps": [{"a": "ACME-42", "b": "acme/web#12", "note": "both edit checkout.py"}],
     "gate_mode": "a reviewer merges; the owner clicks only restricted paths",
     "why_not_routed": {"ACME-42": {"reason": "no seat with headroom", "first_seen": "...", "last_seen": "..."}},
     "settings": {"timezone": "America/New_York", "review_hours": "4"},
     "unread": [{"source": "seats", "reason": "no seat read granted"}],
     "factory": {"name": "web", "workspace": "acme", "source": "repository", "first": true}}

``factory`` (skill scopes group 15) names the factory every read was made for: the diagnosis opens with
``Factory: <name> (workspace <name>; from <source words>)``, and ``first`` adds how to change it.

``settings`` (optional) overlays the built-in defaults (``DEFAULTS``: labels, verdict words,
thresholds, the decision-block header and answer prefix, the timezone); an unknown key is refused.

Only the parts the subject needs are required. A source the agent could not read is left out and
named in ``unread``; the diagnosis says so instead of guessing.

``why_not_routed`` is the router's current reason for passing over each card or PR it is not
routing, keyed by card key or ``owner/repo#n``. A subject with no entry is not being passed over
(or the record was not read: then it is named in ``unread``).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path

DEFAULTS: dict = {
    "tracker": "linear",
    "teams": [],
    "projects": [],
    "register": "",
    "policy": "",
    "forge": "github",
    "repos": [],
    "owner": "",
    "owner_label": "needs:owner",
    "architect_label": "needs:architect",
    "owner_gate_labels": [],
    "closed_states": ["Done", "Canceled", "Cancelled", "Duplicate"],
    "done_state": "Done",
    "ship_verdicts": ["SHIP", "SHIP-WITH-NITS", "APPROVE", "APPROVED"],
    "rework_verdicts": ["REWORK", "REQUEST_CHANGES", "CHANGES_REQUESTED"],
    "available_statuses": ["available", "idle", "busy"],
    "stuck_hours": "24",
    "review_hours": "4",
    "rail_window_hours": "24",
    "terminal_marker": "",
    "decision_header": "❓ DECISION NEEDED",
    "answer_prefix": "**Decision:**",
    "audit": "a comment on the card",
    "timezone": "UTC",
}
CONFIG_KEYS = ("name", "fleet", *DEFAULTS)
LIST_KEYS = {k for k, v in DEFAULTS.items() if isinstance(v, list)}
CLOSED_TYPES = {"completed", "canceled"}
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# What the troubleshooter may do about a finding (FR-11): act on an existing card, draft a new card
# and file it only on the requester's yes, or name who acts and do nothing.
ACT = "act — a board operation on an existing card; do it and audit it"
CONFIRM = "confirm — a new card; draft it and file it only after the requester says yes"
HAND_OFF = "hand off — needs someone else; name them and do nothing"
NONE = "none — it is moving; nothing to fix"


# --- config ---------------------------------------------------------------------------------

def config_from(snapshot: dict) -> dict:
    """The diagnosis settings: the built-in defaults overlaid with the snapshot's optional
    ``settings`` map (the same keys as ``DEFAULTS``, plus ``name`` and ``fleet``). Raises ValueError
    on an unknown key or a bad value."""
    given = snapshot.get("settings") or {}
    if not isinstance(given, dict):
        raise ValueError("'settings' must be a map of setting names to values")
    unknown = sorted(set(given) - set(CONFIG_KEYS))
    if unknown:
        raise ValueError(f"unknown setting(s) {unknown}; allowed {list(CONFIG_KEYS)}")
    data = dict(given)
    for key in LIST_KEYS:
        if isinstance(data.get(key), str):
            data[key] = [data[key]]
    if data.get("fleet") == []:
        data["fleet"] = {}
    if "fleet" in data and not isinstance(data["fleet"], dict):
        raise ValueError("'fleet' must be a map of read names (leave it out when there is no fleet)")
    data["name"] = str(data.get("name") or snapshot.get("workspace") or "workspace")
    cfg = {**DEFAULTS, **data}
    zone(cfg)
    for key in ("stuck_hours", "review_hours", "rail_window_hours"):
        float(cfg[key])
    return cfg


# --- time -----------------------------------------------------------------------------------

def zone(cfg: dict) -> tzinfo:
    name = cfg.get("timezone") or "UTC"
    if name.upper() == "UTC":
        return timezone.utc
    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    except ImportError as exc:  # pragma: no cover - Python < 3.9
        raise ValueError("timezone needs Python 3.9+ (zoneinfo); use UTC") from exc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown timezone {name!r} (pip install tzdata where the OS has none)") from exc


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def stamp(ts: datetime, tz: tzinfo, now: datetime) -> str:
    local = ts.astimezone(tz)
    if local.date() == now.astimezone(tz).date():
        return f"{local:%H:%M} today"
    return f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local:%H:%M}"


def as_of(now: datetime, tz: tzinfo) -> str:
    local = now.astimezone(tz)
    return f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local.year} {local:%H:%M} {local.tzname()}"


def age(delta: timedelta) -> str:
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return f"{max(delta.total_seconds() / 60, 0):.0f} min"
    return f"{hours / 24:.0f} d" if hours >= 48 else f"{hours:.0f} h"


# --- diagnosis ------------------------------------------------------------------------------

class Ctx:
    def __init__(self, snapshot: dict, cfg: dict, now: datetime) -> None:
        self.s, self.cfg, self.now, self.tz = snapshot, cfg, now, zone(cfg)
        self.stuck = timedelta(hours=float(cfg["stuck_hours"]))
        self.review = timedelta(hours=float(cfg["review_hours"]))

    def when(self, value: str) -> str:
        return stamp(parse_ts(value), self.tz, self.now)

    def since(self, value: str) -> timedelta:
        return self.now - parse_ts(value)

    def seat(self, name: str | None) -> dict | None:
        return next((s for s in self.s.get("seats", []) if s.get("name") == name), None)

    def seat_free(self, seat: dict) -> bool:
        return (seat.get("status") in self.cfg["available_statuses"] and seat.get("routable", True) is not False
                and max(seat.get("quota_5h") or 0, seat.get("quota_week") or 0) < 100)

    def candidate(self, exclude: str | None) -> str | None:
        """The free seat with the most headroom, if the snapshot read any seats."""
        free = [s for s in self.s.get("seats", []) if s.get("name") != exclude and self.seat_free(s)]
        free.sort(key=lambda s: (max(s.get("quota_5h") or 0, s.get("quota_week") or 0), s["name"]))
        return free[0]["name"] if free else None


def card_is_open(card: dict, cfg: dict) -> bool:
    kind = card.get("state_type")
    if kind:
        return kind not in CLOSED_TYPES
    return card.get("state") not in cfg["closed_states"]


def pr_ref(pr: dict) -> str:
    return f"{pr['repo']}#{pr['number']}"


def short(sha: str | None) -> str:
    return (sha or "?")[:7]


def router_evidence(subject: str, c: Ctx) -> str | None:
    """The router's current reason for passing over ``subject``, or None when it has no entry."""
    entry = (c.s.get("why_not_routed") or {}).get(subject)
    if not isinstance(entry, dict):
        return None
    line = f"router: passes over {subject} — {entry.get('reason') or 'no reason given'}"
    if entry.get("first_seen"):
        line += f", since {c.when(entry['first_seen'])}"
    if entry.get("last_seen"):
        line += f", last seen {c.when(entry['last_seen'])}"
    return line


def verdict_at_head(pr: dict) -> tuple[dict | None, dict | None]:
    """The newest verdict at the PR's current head, and the newest one at any older head."""
    verdicts = sorted(pr.get("verdicts", []), key=lambda v: v.get("at", ""))
    at_head = [v for v in verdicts if v.get("head_sha") and v.get("head_sha") == pr.get("head_sha")]
    older = [v for v in verdicts if v not in at_head]
    return (at_head[-1] if at_head else None), (older[-1] if older else None)


def pr_evidence(pr: dict, c: Ctx) -> str:
    if pr.get("state") == "merged":
        return f"forge: {pr_ref(pr)} merged {c.when(pr['merged_at'])}" if pr.get("merged_at") else f"forge: {pr_ref(pr)} merged"
    if pr.get("state") != "open":
        return f"forge: {pr_ref(pr)} {pr.get('state', '?')}"
    current, stale = verdict_at_head(pr)
    bits = ["draft" if pr.get("draft") else "ready", f"checks {pr.get('checks', 'unknown')}", f"head {short(pr.get('head_sha'))}"]
    if current:
        bits.append(f"verdict {current['verdict']} at head ({current.get('reviewer', '?')}, {c.when(current['at'])})")
    else:
        bits.append("no verdict at head")
    if stale:
        bits.append(f"older verdict {stale['verdict']} at {short(stale.get('head_sha'))} is stale")
    return f"forge: {pr_ref(pr)} " + ", ".join(bits)


def judge_open_pr(pr: dict, card: dict | None, c: Ctx) -> tuple[str, str, str]:
    """(waits on, fix authority, fix) for an open, ready PR."""
    cfg = c.cfg
    ref = pr_ref(pr)
    current, _ = verdict_at_head(pr)
    verdict = (current or {}).get("verdict", "").upper()
    builder = (card or {}).get("delegate") or "its builder"
    quiet = c.since(pr["updated_at"]) if pr.get("updated_at") else timedelta(0)
    if pr.get("checks") == "red":
        if quiet > c.stuck:
            return (f"the builder ({builder}) — a red check on {ref} nobody has picked up for {age(quiet)}", ACT,
                    f"re-dispatch the card to {builder} with the failing check named; if {builder} cannot take it, re-home it")
        return f"the builder ({builder}) — a red check on {ref}", NONE, f"{builder} holds it; check again after {cfg['stuck_hours']} h"
    if verdict in [v.upper() for v in cfg["rework_verdicts"]]:
        if quiet > c.stuck:
            return (f"the builder ({builder}) — rework asked at head {short(pr.get('head_sha'))}, no push for {age(quiet)}", ACT,
                    f"re-dispatch the rework to {builder}, or re-home it if {builder} cannot take it")
        return f"the builder ({builder}) — rework in flight on {ref}", NONE, "the rework is under way"
    if verdict not in [v.upper() for v in cfg["ship_verdicts"]]:
        waiting = c.since(pr.get("ready_at") or pr["updated_at"]) if (pr.get("ready_at") or pr.get("updated_at")) else timedelta(0)
        if waiting > c.review:
            seen = f"verdict {current['verdict']} is neither ship nor rework" if current else "no verdict"
            return (f"a reviewer — {seen} at head {short(pr.get('head_sha'))} on {ref}, ready {age(waiting)}", ACT,
                    f"re-dispatch the review of {ref} at head {short(pr.get('head_sha'))} to a reviewer who did not write it")
        return f"a reviewer — {ref} ready {age(waiting)}, inside the review window", NONE, "the review is due"
    if pr.get("checks") != "green":
        return f"the merge step — verdict in, checks {pr.get('checks', 'unknown')} on {ref}", NONE, "checks are still running"
    gate = set(cfg["owner_gate_labels"]) & (set(pr.get("labels", [])) | set((card or {}).get("labels", [])))
    if gate or (cfg["owner"] and cfg["owner"] in pr.get("review_requests", [])):
        why = f"label {sorted(gate)[0]}" if gate else "review requested from the owner"
        return (f"the owner — {ref} is at the owner's gate ({why})", HAND_OFF,
                "the owner's merge click; never approve or merge it yourself")
    return (f"the merge step — {ref} has a passing verdict at head and green checks", HAND_OFF,
            "whoever merges in this workspace; never approve or merge it yourself")


def diagnose_card(c: Ctx) -> dict:
    cfg = c.cfg
    card = c.s["card"]
    prs = [p for p in c.s.get("prs", []) if p.get("card", card["id"]) == card["id"]]
    open_prs = [p for p in prs if p.get("state") == "open"]
    merged = [p for p in prs if p.get("state") == "merged"]
    delegate = card.get("delegate")
    title = f"{card['id']} {card.get('title', '')}".strip()
    evidence = [f"tracker: {card['id']} {card.get('state', '?')}, delegate {delegate or 'none'}, "
                f"labels {', '.join(card.get('labels', [])) or 'none'}, last update {c.when(card['updated_at'])}"]
    evidence += [pr_evidence(p, c) for p in sorted(prs, key=lambda p: p["number"])]
    routed = [router_evidence(s, c) for s in [card["id"], *(pr_ref(p) for p in sorted(open_prs, key=lambda p: p["number"]))]]
    evidence += [line for line in routed if line]
    labels = set(card.get("labels", []))

    if not card_is_open(card, cfg):
        waits, auth, fix = f"nobody — {card['id']} is {card.get('state')}", NONE, "closed; not stuck"
        if open_prs:
            waits = f"nobody — {card['id']} is {card.get('state')} but {pr_ref(open_prs[0])} is still open"
            auth, fix = HAND_OFF, "a finding, not a board fix: tell the requester the tracker and the forge disagree"
    elif cfg["owner_label"] in labels:
        waits, auth, fix = (f"the owner — an open {cfg['owner_label']} question", HAND_OFF,
                            "the owner answers the open decision block; do not answer it for them")
    elif cfg["architect_label"] in labels:
        waits, auth, fix = (f"the architect — an open {cfg['architect_label']} question", ACT,
                            f"rule on it in the description (lettered pick under a RULED heading, or a "
                            f"{cfg['answer_prefix']} reply) and clear {cfg['architect_label']} once every open block is answered")
    elif card.get("blocked_by"):
        waits, auth, fix = (f"{', '.join(card['blocked_by'])} — blocked by it", NONE,
                            f"troubleshoot {card['blocked_by'][0]} instead")
    elif merged and not open_prs:
        waits, auth, fix = (f"nobody — {pr_ref(merged[-1])} merged but the card still reads {card.get('state')}", ACT,
                            f"move {card['id']} to {cfg['done_state']}")
    elif open_prs and not open_prs[0].get("draft"):
        waits, auth, fix = judge_open_pr(open_prs[0], card, c)
    elif not delegate:
        target = c.candidate(None)
        entry = (c.s.get("why_not_routed") or {}).get(card["id"])
        reason = entry.get("reason") if isinstance(entry, dict) else None
        waits = f"the router — it passes over {card['id']}: {reason}" if reason else f"nobody — {card['id']} has no delegate"
        auth = ACT
        fix = f"route it: set the delegate to {target}" if target else "route it: set a delegate, or move it where the router claims"
    else:
        seat = c.seat(delegate)
        quiet = c.since(card["updated_at"])
        if seat and not c.seat_free(seat):
            target = c.candidate(delegate)
            waits, auth = f"{delegate} — the seat is {seat.get('status', 'unavailable')}", ACT
            fix = f"re-home: change the delegate from {delegate} to {target}" if target else "re-home when a seat frees; none has headroom now"
        elif quiet > c.stuck:
            target = c.candidate(delegate)
            waits, auth = f"{delegate} — no update for {age(quiet)}", ACT
            fix = (f"re-home: change the delegate from {delegate} to {target}" if target
                   else f"re-dispatch to {delegate} (re-set the delegate so the claim fires again)")
        else:
            waits, auth, fix = f"{delegate} — building, last update {age(quiet)} ago", NONE, "it is moving"

    also = []
    marker = cfg["terminal_marker"]
    if marker and any(marker in (m.get("body") or "") for m in card.get("comments", [])):
        also.append("the card hit its terminal rework bounce: run the terminal-bounce scan "
                    "(references/terminal-bounce-scan.md) once for this family")
    return {"title": title, "waits": waits, "evidence": evidence, "auth": auth, "fix": fix, "also": also}


def diagnose_pr(c: Ctx) -> dict:
    subject = c.s["subject"]
    pr = next(p for p in c.s.get("prs", []) if pr_ref(p) == subject["id"])
    card = c.s.get("card")
    evidence = [pr_evidence(pr, c)]
    router = router_evidence(pr_ref(pr), c) if pr.get("state") == "open" else None
    if router:
        evidence.append(router)
    if pr.get("state") != "open":
        waits, auth, fix = f"nobody — {pr_ref(pr)} is {pr.get('state')}", NONE, "not stuck"
    elif pr.get("draft"):
        waits, auth, fix = f"the builder — {pr_ref(pr)} is a draft", NONE, "a draft is the builder's until it is marked ready"
    else:
        waits, auth, fix = judge_open_pr(pr, card, c)
    return {"title": f"{pr_ref(pr)} {pr.get('title', '')}".strip(), "waits": waits, "evidence": evidence,
            "auth": auth, "fix": fix, "also": []}


def diagnose_seat(c: Ctx) -> dict:
    name = c.s["subject"]["id"]
    seat = c.seat(name)
    if seat is None:
        raise KeyError(f"seat {name!r} is not in the snapshot's seats")
    quota = ", ".join(f"{label} {seat[k]:g}%" for k, label in (("quota_5h", "5h"), ("quota_week", "week")) if seat.get(k) is not None)
    evidence = [f"fleet: {name} {seat.get('status', 'unknown')}" + (f" ({quota})" if quota else "")
                + (", not routable" if seat.get("routable") is False else "")]
    held = [cd for cd in c.s.get("cards", []) if cd.get("delegate") == name and card_is_open(cd, c.cfg)]
    if held:
        evidence.append("tracker: holds " + ", ".join(cd["id"] for cd in held))
    if c.seat_free(seat):
        return {"title": f"seat {name}", "waits": f"nobody — {name} is {seat.get('status')}", "evidence": evidence,
                "auth": NONE, "fix": "the seat is free", "also": []}
    reset = f" until {c.when(seat['resets_at'])}" if seat.get("resets_at") else ""
    target = c.candidate(name)
    if not held:
        fix, auth = "nothing it holds needs moving", NONE
    elif target:
        fix, auth = f"re-home {', '.join(cd['id'] for cd in held)} to {target}", ACT
    else:
        fix, auth = "re-home its cards when a seat frees; none has headroom now", NONE
    return {"title": f"seat {name}", "waits": f"the seat's window{reset} — {name} is {seat.get('status', 'unavailable')}",
            "evidence": evidence, "auth": auth, "fix": fix, "also": []}


def diagnose_rail(c: Ctx) -> dict:
    rail = c.s["subject"]["id"]
    window = timedelta(hours=float(c.cfg["rail_window_hours"]))
    events = sorted((e for e in c.s.get("rail_events", []) if e.get("rail") == rail and c.since(e["at"]) <= window),
                    key=lambda e: e["at"])
    bad = [e for e in events if e.get("outcome") in ("error", "refused", "failed", "denied")]
    label = f"{float(c.cfg['rail_window_hours']):g} h"
    evidence = [f"rails: {rail} ran {len(events)} times in {label}, {len(bad)} failed"]
    if not bad:
        return {"title": f"rail {rail}", "waits": "nobody — no failure in the window", "evidence": evidence,
                "auth": NONE, "fix": "the rail is healthy", "also": []}
    last = bad[-1]
    evidence.append(f"rails: last failure {c.when(last['at'])}: {last.get('message', '')}")
    return {"title": f"rail {rail}", "waits": f"a fix to the rail — {rail} failed {len(bad)} times since {c.when(bad[0]['at'])}",
            "evidence": evidence, "auth": CONFIRM,
            "fix": f"dupe-check, then draft a card \"{rail} failing: {last.get('message', '')}\" for the factory to build",
            "also": []}


KINDS = {"card": diagnose_card, "pr": diagnose_pr, "seat": diagnose_seat, "rail": diagnose_rail}
# Where the factory came from, in the words of the answer's first line (spec factory-context); the same
# words as factory-status's scripts/status.py, kept here so each script runs on its own.
SOURCE_WORDS = {"request": "your request", "choice": "your choice", "repository": "this repository",
                "only": "your only factory"}
CHANGE_LINE = 'To change it, say "use factory <name>"; that holds for this session only.'


def factory_lines(factory: object) -> list[str]:
    """The answer's first line, naming the factory, its workspace and where it came from, and on a
    session's first answer the line that says how to change it."""
    if not isinstance(factory, dict) or not isinstance(factory.get("name"), str) or not factory["name"].strip():
        raise ValueError("'factory' must be a map with the factory's 'name'")
    source = factory.get("source")
    if source not in SOURCE_WORDS:
        raise ValueError(f"factory source {source!r} is not one of {sorted(SOURCE_WORDS)}")
    lines = [f"Factory: {factory['name']} (workspace {factory.get('workspace') or '?'}; from {SOURCE_WORDS[source]})"]
    if factory.get("first"):
        lines.append(CHANGE_LINE)
    return lines


def render(snapshot: dict, cfg: dict, now: datetime | None = None) -> str:
    now = now or parse_ts(snapshot["generated_at"])
    kind = snapshot.get("subject", {}).get("kind")
    if kind not in KINDS:
        raise ValueError(f"subject.kind must be one of {sorted(KINDS)}, got {kind!r}")
    c = Ctx(snapshot, cfg, now)
    d = KINDS[kind](c)
    unread = [f"{u.get('source', '?')}: {u.get('reason', 'not read')}" if isinstance(u, dict) else str(u)
              for u in snapshot.get("unread", [])]
    if cfg["register"] and "overlaps" not in snapshot and not any(u.startswith("overlaps") for u in unread):
        unread.append("overlaps: not in the snapshot; not read")
    subject_id = snapshot["subject"].get("id")
    overlaps = [o for o in snapshot.get("overlaps", [])
                if subject_id in (o.get("a"), o.get("b")) or d["title"].split(" ", 1)[0] in (o.get("a"), o.get("b"))]
    out = factory_lines(snapshot["factory"]) if "factory" in snapshot else []
    out += [f"Diagnosis — {cfg['name']} — {d['title']} — as of {as_of(now, c.tz)}",
            f"Waits on: {d['waits']}", "Evidence:"]
    out += [f"- {line}" for line in d["evidence"]]
    out += [f"- register: {o['a']} overlaps {o['b']}" + (f" — {o['note']}" if o.get("note") else "") for o in overlaps]
    out.append(f"Fix ({d['auth']}): {d['fix']}")
    if snapshot.get("gate_mode"):
        out.append(f"Gate: {snapshot['gate_mode']}")
    if d["auth"] == ACT:
        out.append(f"Audit: one line in {cfg['audit']} — when, what changed, why, how to undo it")
    out += [f"Also: {line}" for line in d["also"]]
    if unread:
        out.append("Not read (diagnosis is partial):")
        out += [f"- {line}" for line in unread]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("diagnose",))
    ap.add_argument("--snapshot", help="snapshot JSON file (default: stdin); its optional 'settings' overlay the defaults")
    ap.add_argument("--now", help="ISO time to diagnose at (default: the snapshot's generated_at)")
    args = ap.parse_args(argv)
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8") if args.snapshot else sys.stdin.read())
    try:
        cfg = config_from(snapshot)
    except ValueError as exc:
        print(f"diagnose: settings: {exc}", file=sys.stderr)
        return 2
    now = parse_ts(args.now) if args.now else None
    try:
        sys.stdout.write(render(snapshot, cfg, now))
    except (KeyError, ValueError, StopIteration) as exc:
        print(f"diagnose: snapshot does not hold what the subject needs: {exc!r}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
