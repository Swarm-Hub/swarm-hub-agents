#!/usr/bin/env python3
"""factory-status (SWC-7265): turn a snapshot of the tracker and the forge into a short, dated status
report, on demand.

The agent gathers a snapshot with its own tools (a Linear MCP or API, ``gh`` or a GitHub MCP, and
optionally the fleet reads), writes it to a scratch file, then runs ``render``. Stdlib only, so it
runs wherever the skill is copied. ``references/sections.md`` is the spec this script implements;
an agent without code execution writes the same report from it by hand.

Snapshot (``--snapshot <file>`` or stdin)::

    {"generated_at": "2026-10-10T05:45:00Z",
     "cards": [{"id": "ACME-1", "title": "...", "state": "In Progress", "state_type": "started",
                "delegate": "bob", "labels": ["needs:owner"], "updated_at": "2026-10-09T08:00:00Z"}],
     "prs":   [{"repo": "acme/web", "number": 12, "title": "...", "state": "open", "draft": false,
                "card": "ACME-1", "labels": [], "review_requests": ["alice"],
                "updated_at": "...", "merged_at": null}],
     "fleet": {"seats": [{"name": "tom", "status": "capped", "quota_5h": 100, "quota_week": 71}],
               "rail_errors": [{"at": "...", "rail": "review-dispatch", "message": "..."}]},
     "incidents": [{"id": "INC-3", "title": "...", "opened_at": "..."}],
     "flow_health": {"factory_id": "...", "evaluated_at": "...", "age_minutes": 5, "current": true,
                     "silence_limit_minutes": 30,
                     "verdict": {"state": "attention", "signals": ["review-wait"], "not_applicable": []},
                     "areas": {"flow": {"state": "attention", "signals": ["review-wait"], "not_applicable": []}},
                     "signals": {"paused": false, "signals": {"review-wait": {
                         "title": "Review waiting", "unit": "minutes", "area": "flow", "state": "breach",
                         "value": 70, "threshold": 60, "refs": [{"repo": "acme/web", "pr": 12, "age_min": 70}]}}},
                     "incidents": [{"id": "...", "signal": "review-wait", "opened_at": "...",
                                    "acknowledged_at": null}]},
     "questions": {"open": 3, "may_answer": [{"label": "Q4", "card": {"key": "ACME-1", "title": "..."},
                                              "question": "...", "answer_role": "member",
                                              "opened_at": "...", "due_at": "..."}]},
     "cost": {"period": "7d", "total_usd": 6, "metered_usd": 2, "subscription_usd": 4, "list_price_usd": 17},
     "gate_mode": "a reviewer merges; the owner clicks only Tier-3",
     "overlaps": [{"a": "ACME-1", "b": "acme/web#12", "note": "both edit checkout.py"}],
     "rule_speed": {"rules": [{"rule": "review-dispatch", "mode": "events", "actions": 40,
                               "median_s": 12, "p95_s": 48, "target_s": 60}],
                    "background_share_pct": 1.2},
     "parked": [{"item": "acme/web#12", "rule": "auto-promote", "reason": "forge timeout",
                 "parked_at": "2026-10-10T05:00:00Z"}],
     "workspace": "name for the header when settings carry no name",
     "settings": {"timezone": "America/New_York", "stuck_hours": "24"},
     "unread": [{"source": "fleet", "reason": "factory_status read timed out"}],
     "read_via": {"cards": "list kind work", "prs": "list kind prs"},
     "factory": {"name": "web", "workspace": "acme", "source": "repository", "first": true}}

``factory`` (skill scopes group 15) names the factory every read was made for; the report's first line
is ``Factory: <name> (workspace <name>; from <source words>)``, and ``first`` adds how to change it.
A factory's snapshot (skill scopes group 16) also reports its ``flow_health`` (the factory's row of the health
read, as the read gives it), its open ``incidents``, its ``cost`` for the period with the price basis on the line,
and its open ``questions``: those the caller may answer, then the count of all of them. Any of the four it does not
carry is named under Not read: an unread flow health reading is never reported as healthy.
``flow`` (flow-health-coverage group 11, "The status skill answers from the verdict") gives the short answer to
"how is this factory's flow" from ``factory``, ``flow_health`` (the row, with its open incidents) and ``unread``
alone. The verdict, the areas and whether the reading is current are the read's; the script computes none of them.
A failed read, a reading that is not current and a row with no verdict each say so and never call the factory
healthy.
A factory's snapshot also carries ``waiting`` (the rows of `list` kind `factory_waiting`: ``kind``, ``title``,
``card``, ``pr``, ``waits_on``, ``opened_at``, ``overdue``), ``programmes`` (the rows of `list` kind `programmes`:
``parent``, ``approved``, ``groups`` with ``number``, ``state``, ``hold``) and ``rulings`` (the first page of `list`
kind `rulings`) and ``advisor`` (``proposals``: the rows of `list` kind `advisor_proposals` as they come, open and
past, each with ``state`` and ``age_seconds``; ``state``: `list` kind `advisor_state`, with ``enabled`` and
``last_run`` (``ended_at``, ``outcome``) or null); each one missing is named under Not read, and so is an
``advisor`` without its ``state``, or on without its ``proposals``; and ``role_scorecards`` (the rows of `list` kind
`role_scorecards` with the factory's id: ``template``, ``roles``, ``computed_at`` and ``measures``, each measure
``value``, ``people`` (the planner's baseline), ``flag`` and, when it has no figure, ``unreadable`` or
``not_applicable`` with its ``reason``; a factory with none gives ``[]`` and no line). They read the platform, not the tracker, so a snapshot
with no ``cards`` and no ``prs`` still renders them.
``checkin`` renders the factory skill's check-in from ``factory``, ``platform_url``, ``waiting`` (the rows of `list`
kind `waiting`), ``questions`` (the rows of `list` kind `questions` with ``may_answer``, for each question's options),
``people_queue`` (``"off"`` when the waiting read was refused for that reason), ``answered`` (what the person answered,
each with the action's ``result`` or the platform's ``refused`` words) and ``unread``.
All of a person's factories are ``{"generated_at": ..., "workspace": ..., "factories": [<snapshot>, ...]}``:
one section per factory, each rendered from its own snapshot, and no figure added across them.

``settings`` (optional) overlays the built-in defaults (``DEFAULTS``: labels, states, thresholds, the
token cap, the timezone, and the optional ``register``, ``policy``, ``rules``, ``incidents`` and
``fleet`` read names); an unknown key is refused.

``read_via`` (optional) names the read behind each source, for example the platform MCP tool and kind
it came from; the report prints it as one ``read via:`` line that is never trimmed, so every figure
can be traced to the read that gave it.

``cards`` and ``prs`` are required sources; ``fleet`` and ``incidents`` are optional and render
only when the settings name them or the snapshot carries them. A source the agent could not read
is left out of the snapshot and named in ``unread``; the report says so instead of guessing.

Tokens are estimated as ceil(chars / 4), which over-counts English prose, so the cap holds.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path

DEFAULTS: dict = {
    "tracker": "linear",
    "teams": [],
    "projects": [],
    "forge": "github",
    "repos": [],
    "owner": "",
    "owner_label": "needs:owner",
    "architect_label": "needs:architect",
    "owner_gate_labels": [],
    "register": "",
    "policy": "",
    "rules": "",
    "active_states": ["Todo", "In Progress", "In Review"],
    "closed_states": ["Done", "Canceled", "Cancelled", "Duplicate"],
    "state_order": ["Backlog", "Todo", "In Progress", "In Review", "Done", "Canceled"],
    "stuck_hours": "24",
    "merge_window_hours": "24",
    "token_cap": "800",
    "timezone": "UTC",
}
CONFIG_KEYS = ("name", "incidents", "fleet", *DEFAULTS)
LIST_KEYS = {k for k, v in DEFAULTS.items() if isinstance(v, list)}
# Linear's portable state types; when a card carries one it decides open/closed over the name.
ACTIVE_TYPES = {"unstarted", "started"}
CLOSED_TYPES = {"completed", "canceled"}
# Where the factory came from, in the words of the answer's first line (spec factory-context).
SOURCE_WORDS = {"request": "your request", "choice": "your choice", "repository": "this repository",
                "only": "your only factory"}
CHANGE_LINE = 'To change it, say "use factory <name>"; that holds for this session only.'
# What an all-factories snapshot may carry beside ``factories``: no source, so nothing is merged.
ALL_FACTORIES_KEYS = {"factories", "generated_at", "workspace", "settings", "first"}
# What a factory's report reads beside cards and PRs (skill scopes group 16; what waits, the programmes and the
# rulings since factory-without-architect group 8); a factory snapshot without one names it under Not read.
FACTORY_SOURCES = ("flow_health", "incidents", "cost", "questions", "waiting", "programmes", "rulings", "advisor", "role_scorecards")
# The health read's verdict states that are not ok, worst first: an area in one of them is listed, in this order.
# The verdict is the read's (the watch computes it once); this skill only orders and words it. A state not listed
# here is still listed, after these, and never read as ok.
VERDICT_NOT_OK = ("attention", "unknown", "paused")
# The read that settles the factory from the current checkout (the factory skill's §1, row 3).
REPO_FACTORY_READ = "list kind orchestrator_repo_factory"
# The overview's two money periods, in the words of the cost line.
COST_PERIODS = {"today": "today", "7d": "7 d"}
# The price basis of total_usd (SWC-19868): money spent, never list price.
COST_BASIS = "basis: money spent, API cost plus subscription share, USD"
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


# --- config ---------------------------------------------------------------------------------

def config_from(snapshot: dict) -> dict:
    """The render settings: the built-in defaults overlaid with the snapshot's optional ``settings``
    map (the same keys as ``DEFAULTS``, plus ``name``, ``incidents`` and ``fleet``). The header is
    named from ``settings.name``, else the snapshot's ``workspace``. Nothing is assumed, so no fleet,
    register, rules or incidents section appears unless the settings or the snapshot carry it.
    Raises ValueError on an unknown key or a bad value."""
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
    zone(cfg)  # fail on a bad timezone now, not halfway through a render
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


def stamp(ts: datetime, tz: tzinfo, now: datetime | None = None) -> str:
    """``06:45`` on the same local day as ``now``, ``Thu 8 Oct 06:45`` otherwise."""
    local = ts.astimezone(tz)
    if now is not None and local.date() == now.astimezone(tz).date():
        return f"{local:%H:%M}"
    return f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local:%H:%M}"


def as_of(now: datetime, tz: tzinfo) -> str:
    local = now.astimezone(tz)
    return f"{DAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} {local.year} {local:%H:%M} {local.tzname()}"


def age(delta: timedelta) -> str:
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return f"{max(delta.total_seconds() / 60, 0):.0f} min"
    return f"{hours / 24:.0f} d" if hours >= 48 else f"{hours:.0f} h"


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


# --- report ---------------------------------------------------------------------------------

def card_is_open(card: dict, cfg: dict) -> bool:
    kind = card.get("state_type")
    if kind in CLOSED_TYPES:
        return False
    if kind:
        return True
    return card.get("state") not in cfg["closed_states"]


def card_is_active(card: dict, cfg: dict) -> bool:
    kind = card.get("state_type")
    if kind:
        return kind in ACTIVE_TYPES
    return card.get("state") in cfg["active_states"]


def pr_at_owner_gate(pr: dict, cards: dict, cfg: dict) -> bool:
    if pr.get("state") != "open" or pr.get("draft"):
        return False
    gate = set(cfg["owner_gate_labels"])
    labels = set(pr.get("labels", [])) | set(cards.get(pr.get("card"), {}).get("labels", []))
    return bool(gate & labels) or bool(cfg["owner"] and cfg["owner"] in pr.get("review_requests", []))


def rule_speed_lines(speed: dict) -> list[str]:
    """One line per rule in shadow or events mode. With none, one sentence and no times; a rule with
    no action in the window gets no figure, never ``0 s``."""
    rules = [r for r in speed.get("rules", []) if r.get("mode") in ("shadow", "events")]
    if not rules:
        return ["every rule runs in the serial pass; no times"]
    lines = []
    for r in sorted(rules, key=lambda r: r.get("rule", "")):
        head = f"{r.get('rule', '?')} {r['mode']}"
        target = r.get("target_s")
        shown = "?" if target is None else f"{target:g}"
        if r["mode"] == "shadow":
            lines.append(f"{head} — decides and records, does not act; no times")
        elif r.get("median_s") is None or r.get("p95_s") is None:
            lines.append(f"{head} — no actions in 7 d; target {shown} s")
        else:
            verdict = "" if target is None else (" — inside" if r["p95_s"] <= target else " — over")
            lines.append(f"{head} — median {r['median_s']:g} s, 95th {r['p95_s']:g} s, target {shown} s{verdict}")
    share = speed.get("background_share_pct")
    if share is not None and any(r["mode"] == "events" for r in rules):
        lines.append(f"found only by the background check: {share:g}%" + (" (events are being missed)" if share > 2 else ""))
    return lines


def cost_line(cost: object) -> str:
    """`cost <period>: $T (API $M, subscriptions $S) · basis: … · list price $L` from the overview's money
    figures for one period (`today` unless the snapshot names `7d`). The total is the money spent, and the
    line says so; list price is LiteLLM's price for the same tokens and is always labelled so it is never
    read as spend. A figure the read did not give is left out, not zeroed. A subscription billed in another
    currency is left out of the total by the read, and the basis names it rather than converting it."""
    if not isinstance(cost, dict) or not isinstance(cost.get("total_usd"), (int, float)):
        return ""
    period = cost.get("period", "today")
    if period not in COST_PERIODS:
        raise ValueError(f"cost period {period!r} is not one of {sorted(COST_PERIODS)}")
    money = lambda key: f"${cost[key]:,.2f}" if isinstance(cost.get(key), (int, float)) else None  # noqa: E731
    parts = [f"{label} {money(key)}" for label, key in (("API", "metered_usd"), ("subscriptions", "subscription_usd"))
             if money(key)]
    line = f"cost {COST_PERIODS[period]}: {money('total_usd')}" + (f" ({', '.join(parts)})" if parts else "")
    basis = COST_BASIS
    other = cost.get("subscription_other_currencies")
    if isinstance(other, list) and other:
        basis += f" ({', '.join(str(c) for c in other)} subscriptions left out, not converted)"
    line += f" · {basis}"
    if money("list_price_usd"):
        line += f" · list price {money('list_price_usd')}"
    return line


def _verdict_map(value: object, where: str) -> dict | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError(f"'{where}' must be a verdict (a map with 'state'), or null")
    if not isinstance(value.get("signals", []), list) or not isinstance(value.get("not_applicable", []), list):
        raise ValueError(f"'{where}.signals' and '{where}.not_applicable' must be lists")
    return value


def flow_row(row: object) -> dict:
    """The factory's row of the health read (`list` kind `flow_health` with its `factory_id`), checked: its
    ``verdict`` (or None when the row has none), its ``areas``, ``current``, ``age_minutes`` and the signal
    entries of its reading document. The verdict, the areas and whether the reading is current are the read's
    own; nothing here recomputes them. Raises ValueError on a malformed row."""
    if not isinstance(row, dict):
        raise ValueError("'flow_health' must be the factory's row of the health read (a map)")
    areas = {} if row.get("areas") is None else row["areas"]
    if not isinstance(areas, dict):
        raise ValueError("'flow_health.areas' must map each area's name to its verdict")
    doc = row.get("signals") or {}
    entries = doc.get("signals") if isinstance(doc, dict) else None
    entries = {} if entries is None else entries
    if not isinstance(entries, dict) or not all(isinstance(e, dict) for e in entries.values()):
        raise ValueError("'flow_health.signals.signals' must map each signal's name to its entry")
    minutes = row.get("age_minutes")
    if minutes is not None and (isinstance(minutes, bool) or not isinstance(minutes, (int, float))):
        raise ValueError("'flow_health.age_minutes' must be a number of minutes, or null")
    incidents = row.get("incidents")
    if incidents is not None and (not isinstance(incidents, list) or not all(isinstance(i, dict) for i in incidents)):
        raise ValueError("'flow_health.incidents' must be the list of the factory's open incidents")
    return {
        "verdict": _verdict_map(row.get("verdict"), "flow_health.verdict"),
        "areas": {str(a): _verdict_map(v, f"flow_health.areas.{a}") for a, v in areas.items()},
        # Fail closed: only an explicit true is current. A row that does not say is not current.
        "current": row.get("current") is True,
        "age_minutes": minutes,
        "limit": row.get("silence_limit_minutes"),
        "at": parse_ts(row["evaluated_at"]) if row.get("evaluated_at") else None,
        "entries": entries,
        "incidents": incidents,
    }


def _title(name: str, entries: dict) -> str:
    """A signal's title as the reading gives it, else its name: a signal the skill has never heard of reads the same."""
    title = (entries.get(name) or {}).get("title")
    return str(title) if title else name


def reading_when(read: dict, now: datetime, tz: tzinfo) -> str:
    """`reading 13:40, 5 min old` from the read's ``evaluated_at`` and ``age_minutes``."""
    parts = [stamp(read["at"], tz, now)] if read["at"] else []
    if read["age_minutes"] is not None:
        parts.append(f"{age(timedelta(minutes=read['age_minutes']))} old")
    return "reading " + ", ".join(parts) if parts else "reading of unknown age"


def flow_headline(row: object, now: datetime, tz: tzinfo) -> str:
    """`flow health: <verdict> (<signal title>, …) · reading <time>, <age> old` from the health read's row. Not
    current says so with the reading's age; a row with no verdict says it has none. Neither is called healthy."""
    read = flow_row(row)
    if not read["current"]:
        if read["at"] is None and read["age_minutes"] is None:
            return "flow health: not current, the factory has no reading yet; not reported healthy"
        limit = read["limit"]
        old = f"{age(timedelta(minutes=read['age_minutes']))} old" if read["age_minutes"] is not None else "of unknown age"
        at = f" ({stamp(read['at'], tz, now)})" if read["at"] else ""
        past = (f", past the {_num(limit)}-minute silence limit"
                if isinstance(limit, (int, float)) and not isinstance(limit, bool) else "")
        return f"flow health: not current, the reading is {old}{at}{past}; not reported healthy"
    verdict = read["verdict"]
    if verdict is None or not verdict.get("state"):
        return f"flow health: the read gives no verdict · {reading_when(read, now, tz)}; not reported healthy"
    named = [_title(str(n), read["entries"]) for n in verdict.get("signals") or []]
    na = len(verdict.get("not_applicable") or [])
    return (f"flow health: {verdict['state']}" + (f" ({', '.join(named)})" if named else "")
            + f" · {reading_when(read, now, tz)}" + (f" · {na} not applicable" if na else ""))


def flow_health_line(reading: object, now: datetime, tz: tzinfo) -> str:
    """The report's board line: the same verdict and age as the flow answer's first line."""
    return flow_headline(reading, now, tz)


def _num(value: object) -> str:
    return f"{value:g}" if isinstance(value, (int, float)) and not isinstance(value, bool) else "?"


def ref_text(ref: dict) -> str:
    """One item a signal names, from the reading's references (identifiers and numbers, never a title):
    `owner/repo#12 70 min`, `ACME-4 (in-progress) 5 h`, or a repository alone."""
    if ref.get("repo") and ref.get("pr") is not None:
        head = f"{ref['repo']}#{ref['pr']}"
    else:
        head = str(ref.get("key") or ref.get("repo") or ref.get("seat") or ref.get("host") or "")
    if ref.get("stage"):
        head = f"{head} ({ref['stage']})" if head else f"stage {ref['stage']}"
    minutes = ref.get("age_min")
    if isinstance(minutes, (int, float)) and not isinstance(minutes, bool):
        # Minutes up to two hours: "1 h" would hide whether a 60-minute threshold was crossed.
        head += f" {minutes:.0f} min" if minutes < 120 else f" {age(timedelta(minutes=minutes))}"
    if ref.get("reason"):
        head += f" {ref['reason']}"
    return head.strip() or "?"


FLOW_REFS_SHOWN = 3


def signal_answer(name: str, entry: dict | None) -> str:
    """`<title> breach: 70 minutes (threshold 60 minutes) · owner/repo#12 70 min · +2 more`, the title and unit
    from the reading; an unknown signal says it has no value and which sources were not fresh."""
    if not isinstance(entry, dict):
        return f"{name}: not in the reading"
    title = _title(name, {name: entry})
    unit = f" {entry['unit']}" if entry.get("unit") else ""
    state = str(entry.get("state") or "unknown")
    if state == "unknown":
        blind = entry.get("unknown_sources") or []
        line = f"{title} unknown: no value" + (f", sources not fresh: {', '.join(str(s) for s in blind)}" if blind else "")
    else:
        line = f"{title} {state}: {_num(entry.get('value'))}{unit}"
        if entry.get("threshold") is not None:
            line += f" (threshold {_num(entry.get('threshold'))}{unit})"
    refs = [r for r in entry.get("refs") or [] if isinstance(r, dict)]
    # A per-stage signal lists its clear stages too; the answer names only the ones over.
    if any("state" in r for r in refs):
        refs = [r for r in refs if r.get("state") != "ok"]
    parts = [ref_text(r) for r in refs[:FLOW_REFS_SHOWN]]
    if len(refs) > FLOW_REFS_SHOWN:
        parts.append(f"+{len(refs) - FLOW_REFS_SHOWN} more")
    return " · ".join([line, *parts])


def _area_rank(state: object) -> int:
    return VERDICT_NOT_OK.index(state) if state in VERDICT_NOT_OK else len(VERDICT_NOT_OK)


def flow_detail(row: object) -> list[str]:
    """The lines under the flow answer's first line, for a current reading with a verdict: each area that is not
    ok, worst first, with the signals its verdict names (title, value in its unit, threshold, items); then the
    signals that are not applicable, with their reasons. Areas, titles and units come from the read alone."""
    read = flow_row(row)
    verdict = read["verdict"]
    if not read["current"] or verdict is None:
        return []
    entries, out = read["entries"], []
    areas = [(a, v) for a, v in read["areas"].items() if v is not None and v.get("state") != "ok"]
    for area, v in sorted(areas, key=lambda av: _area_rank(av[1].get("state"))):
        out.append(f"- {area}: {v.get('state') or 'no verdict'}" + (f" ({v['reason']})" if v.get("reason") else ""))
        out.extend(f"  - {signal_answer(str(n), entries.get(n))}" for n in v.get("signals") or [])
    if not read["areas"]:  # a row that carries no areas: the verdict's own signals, under no area
        out.extend(f"- {signal_answer(str(n), entries.get(n))}" for n in verdict.get("signals") or [])
    na = [n for n in verdict.get("not_applicable") or [] if isinstance(n, dict)]
    if na:
        out.append("- not applicable: " + " · ".join(
            _title(str(n.get("signal")), entries) + (f" ({n['reason']})" if n.get("reason") else "") for n in na))
    return out


def render_flow(snapshot: dict, cfg: dict, now: datetime | None = None) -> str:
    """The short answer to "how is this factory's flow", from the health read's row alone: the read's verdict and
    the reading's age, each area that is not ok with its signals, and the factory's open incidents the row carries.
    A failed read says so; a reading that is not current says so with its age; neither is called healthy."""
    now = now or parse_ts(snapshot["generated_at"])
    tz = zone(cfg)
    unread = {e.get("source"): e.get("reason", "not read") for e in snapshot.get("unread", []) if isinstance(e, dict)}
    out = factory_lines(snapshot["factory"]) if "factory" in snapshot else []
    # The two reads a health question makes: the repository-to-factory read (when the checkout settled the
    # factory) and the health read. Nothing else in the snapshot is read here.
    settled_by_repo = isinstance(snapshot.get("factory"), dict) and snapshot["factory"].get("source") == "repository"
    reads = [REPO_FACTORY_READ] if settled_by_repo else []
    if "flow_health" in unread or "flow_health" not in snapshot:
        reason = unread.get("flow_health") or "not in the snapshot"
        out.append(f"flow health could not be read ({reason}); the factory is not reported healthy.")
    else:
        row = snapshot["flow_health"]
        out.append(flow_headline(row, now, tz))
        out.extend(flow_detail(row))
        reads.append("list kind flow_health")
        read = flow_row(row)
        if read["incidents"] is None:
            out.append("incidents open: not in the health read")
        else:
            when = lambda v: stamp(parse_ts(v), tz, now)  # noqa: E731
            incidents = sorted(read["incidents"], key=lambda i: i["opened_at"])
            out.append("incidents open:" if incidents else "incidents open: none")
            out.extend(f"- {incident_line(i, when, read['entries'])}" for i in incidents)
    out.append(f"({', '.join(reads + [stamp(now, tz, now)])})")
    return "\n".join(out) + "\n"


def incident_line(incident: dict, when, entries: dict | None = None) -> str:
    """A flow incident names its signal (by the reading's title when the reading has it) and whether anyone has
    acknowledged it; an incident from a tracker read keeps its id and title."""
    if incident.get("title") or "signal" not in incident:
        head = f"{incident['id']} {incident.get('title', '')}"
        return f"{head} — open since {when(incident['opened_at'])}"
    ack = (f"acknowledged {when(incident['acknowledged_at'])}" if incident.get("acknowledged_at")
           else "not acknowledged")
    return f"{_title(str(incident['signal']), entries or {})} — open since {when(incident['opened_at'])}, {ack}"


def question_parts(questions: object, now: datetime, when) -> tuple[list[str], str]:
    """The open questions the caller may answer, oldest first, and the line that counts every open question
    of the factory (from the read without the filter). The count is the section's last line."""
    if not isinstance(questions, dict):
        raise ValueError("'questions' must be a map with 'open' (the count) and 'may_answer' (the list)")
    total, mine = questions.get("open"), questions.get("may_answer", [])
    if not isinstance(total, int) or isinstance(total, bool) or total < 0:
        raise ValueError("'questions.open' must be the count of the factory's open questions")
    if not isinstance(mine, list) or not all(isinstance(q, dict) for q in mine):
        raise ValueError("'questions.may_answer' must be a list of questions")
    if len(mine) > total:
        raise ValueError(f"'questions' lists {len(mine)} the caller may answer but counts {total} open")
    lines = []
    for q in sorted(mine, key=lambda q: q.get("opened_at", "")):
        card = q.get("card") or {}
        head = " ".join(x for x in (card.get("key"), q.get("label")) if x)
        tail = [f"{q['answer_role']} level"] if q.get("answer_role") else []
        if q.get("opened_at"):
            tail.append(f"open {age(now - parse_ts(q['opened_at']))}")
        if q.get("due_at"):
            tail.append(f"due {when(q['due_at'])}")
        lines.append(f"{head}: {q.get('question', '')}" + (f" — {', '.join(tail)}" if tail else ""))
    return lines, f"open questions: {total} in all, {len(mine)} you may answer"


def _rows(value: object, source: str) -> list[dict]:
    if not isinstance(value, list) or not all(isinstance(r, dict) for r in value):
        raise ValueError(f"'{source}' must be the list of rows the read gave")
    return value


def _opened(row: dict, now: datetime) -> timedelta | None:
    """How long an item has been open: from ``opened_at``, else the read's ``age_seconds``."""
    if row.get("opened_at"):
        return now - parse_ts(row["opened_at"])
    secs = row.get("age_seconds")
    if isinstance(secs, (int, float)) and not isinstance(secs, bool):
        return timedelta(seconds=secs)
    return None


def kind_name(kind: object) -> str:
    """A thing a person must do is a task. The platform is renaming the waiting read's kind from `step` to `task`
    (person-inbox-and-nudges group 9) and gives the kind no alias, so both are read as a task."""
    return "task" if kind == "step" else str(kind or "item")


def item_ref(row: dict) -> str:
    """The card key an item is about, else its pull request as ``owner/repo#n``."""
    card, pr = row.get("card") or {}, row.get("pr") or {}
    if isinstance(card, dict) and card.get("key"):
        return str(card["key"])
    if isinstance(pr, dict) and pr.get("repo") and pr.get("number") is not None:
        return f"{pr['repo']}#{pr['number']}"
    return ""


def waiting_lines(rows: object, now: datetime) -> list[str]:
    """One factory's open items (`list` kind `factory_waiting`), oldest first:
    `<kind> <card or pr> <title> — waits on <level>, open <age>[, overdue]`. The level is the read's ``waits_on``
    and overdue is the read's own flag: this skill works out neither."""
    lines = []
    for r in sorted(_rows(rows, "waiting"), key=lambda r: (r.get("opened_at") or "", str(r.get("id", "")))):
        head = " ".join(x for x in (kind_name(r.get("kind")), item_ref(r), str(r.get("title") or "")) if x)
        tail = [f"waits on {r.get('waits_on') or r.get('level') or 'no level'}"]
        opened = _opened(r, now)
        if opened is not None:
            tail.append(f"open {age(opened)}")
        if r.get("overdue") is True:
            tail.append("overdue")
        lines.append(f"{head} — {', '.join(tail)}")
    return lines


# A programme group's states, in the order a reader follows them (the platform's check constraint).
GROUP_STATES = ("planned", "held", "filed", "merged")


def programme_lines(rows: object) -> list[str]:
    """One factory's programmes in the factory's order (`list` kind `programmes`, kept as the read gives them):
    `<parent> <title> — approved|not approved; groups: <state> <n> · …`, then one `held: §<n> <hold>` per held
    group."""
    lines = []
    for p in _rows(rows, "programmes"):
        parent = p.get("parent") or {}
        groups = [] if p.get("groups") is None else p["groups"]
        if not isinstance(groups, list) or not all(isinstance(g, dict) for g in groups):
            raise ValueError("'programmes[].groups' must be the list of the programme's groups")
        tally: dict[str, int] = {}
        for g in groups:
            tally[str(g.get("state") or "unknown")] = tally.get(str(g.get("state") or "unknown"), 0) + 1
        order = [s for s in GROUP_STATES if s in tally] + sorted(s for s in tally if s not in GROUP_STATES)
        counts = " · ".join(f"{s} {tally[s]}" for s in order) or "none"
        head = " ".join(x for x in (parent.get("key"), parent.get("title")) if x) or "programme"
        lines.append(f"{head} — {'approved' if p.get('approved') is True else 'not approved'}; groups: {counts}")
        for g in sorted(groups, key=lambda g: g.get("number") or 0):
            if g.get("state") == "held":
                lines.append(f"held: §{g.get('number', '?')} {g.get('hold') or 'no hold recorded'}")
    return lines


RULINGS_SHOWN = 5


def ruling_text(r: dict) -> str:
    """A standing ruling's text, or an answered decision as `<card> <Q<n>> <question> answered <letter> (<text>)`."""
    if r.get("kind") == "decision":
        card = r.get("card") or {}
        head = " ".join(x for x in (card.get("key"), r.get("label"), r.get("question")) if x)
        answer = f" answered {r['answer']}" if r.get("answer") else ""
        if answer and r.get("answer_text"):
            answer += f" ({r['answer_text']})"
        return head + answer
    return str(r.get("text") or "")


def ruling_lines(rows: object, when) -> list[str]:
    """The newest five of one factory's rulings (`list` kind `rulings`, first page): its answered decisions and
    standing rulings with the workspace's, `<when> <text> — <reason> (<who>)`, a replaced one marked so."""
    rows = sorted(_rows(rows, "rulings"), key=lambda r: r.get("at") or "", reverse=True)[:RULINGS_SHOWN]
    lines = []
    for r in rows:
        who = "by default" if r.get("by_default") is True else str(r.get("by_name") or r.get("by") or "?")
        stamp_ = f"{when(r['at'])} " if r.get("at") else ""
        line = f"{stamp_}{ruling_text(r)} — {r.get('reason') or 'no reason given'} ({who})"
        if r.get("status") == "replaced":
            line += ", replaced"
        lines.append(line)
    return lines


def advisor_gap(advisor: object) -> str | None:
    """Why a snapshot's `advisor` cannot be reported, or None. Without the state the line cannot say on or off;
    an advisor that is on without the proposals read would otherwise read "none open", a guess."""
    if not isinstance(advisor, dict) or not isinstance(advisor.get("state"), dict):
        return "the state (advisor.state.get) is not in the snapshot; not read"
    if advisor["state"].get("enabled") is True and "proposals" not in advisor:
        return "the proposals (advisor.proposals.list) are not in the snapshot; not read"
    return None


def advisor_line(advisor: dict, when) -> str:
    """The factory's advisor in one line (`list` kinds `advisor_proposals` and `advisor_state`, kept under
    `advisor.proposals` and `advisor.state`): `3 open, the oldest 9 days; last run <time>, <outcome>`,
    `none open; last run <time>, <outcome>`, or `the advisor is off`. Its shape is checked by `advisor_gap` first.
    The proposals read returns past proposals after the open ones, each with its `state`: only open ones count."""
    state = advisor["state"]
    if state.get("enabled") is not True:
        return "the advisor is off"
    proposals = [r for r in _rows(advisor["proposals"], "advisor.proposals") if r.get("state", "open") == "open"]
    run = state.get("last_run")
    if run is None:
        last = "no run yet"
    elif isinstance(run, dict):
        # advisor.state.get passes the run's row through: its time is `ended_at`; an outcome is a value such as
        # `nothing_to_propose`, written as words the way the Advisor tab writes it.
        outcome = str(run.get("outcome") or "no outcome recorded").replace("_", " ")
        at = f" {when(run['ended_at'])}" if run.get("ended_at") else " (time not recorded)"
        last = f"last run{at}, {outcome}"
    else:
        raise ValueError("'advisor.state.last_run' must be null or a map (the last run's row)")
    if not proposals:
        return f"none open; {last}"
    ages = [a for a in (r.get("age_seconds") for r in proposals)
            if isinstance(a, (int, float)) and not isinstance(a, bool)]
    oldest = ""
    if ages:
        delta = timedelta(seconds=max(ages))
        oldest = ", the oldest " + (f"{round(delta.total_seconds() / 86400)} days" if delta >= timedelta(hours=48)
                                    else age(delta))
    return f"{len(proposals)} open{oldest}; {last}"


SCORECARD_HEADLINE = {"planner": ("Planner", "first_time_ship", "first-time SHIP"),
                      "verifier": ("Verifier", "settled_share", "settled")}
SCORECARD_STALE = timedelta(days=1)


def _share(value: object) -> str:
    """A share as the read gives it (0 to 1) written as a percentage; any other value as it comes."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value * 100:.0f}%" if 0 <= value <= 1 else f"{value:g}"
    return str(value)


def measure_words(entry: object, label: str, people: bool) -> str:
    """One measure as a phrase: its figure (people's beside it for the planner), or why it has none."""
    if not isinstance(entry, dict):
        return f"{label} not read"
    if entry.get("unreadable"):
        return f"{label} unreadable ({entry.get('reason') or 'no reason given'})"
    if entry.get("not_applicable"):
        return f"{label} not applicable ({entry.get('reason') or 'no reason given'})"
    text = f"{label} {_share(entry.get('value'))}"
    if people and "people" in entry:
        text += f" (people's {_share(entry['people'])})"
    return text


def scorecard_line(card: dict, now: datetime) -> str:
    """One role's scorecard in one line: `Planner: first-time SHIP 80% (people's 65%); flagged: rework_rounds`.
    Older than a day it is said to be not current, so a stale figure is never read as today's."""
    template = str(card.get("template") or "")
    title, key, label = SCORECARD_HEADLINE.get(template, (template.capitalize() or "Role", None, None))
    measures = card.get("measures") if isinstance(card.get("measures"), dict) else {}
    roles = card.get("roles")
    who = f"{title} ({', '.join(map(str, roles))})" if isinstance(roles, list) and roles else title
    if key and key in measures:
        head = measure_words(measures[key], label, template == "planner")
    else:
        head = f"{label or 'headline'} not read"
    flagged = sorted(n for n, m in measures.items() if isinstance(m, dict) and m.get("flag"))
    line = f"{who}: {head}"
    if flagged:
        line += "; flagged: " + ", ".join(flagged)
    if not card.get("computed_at"):
        return line + "; not current (no computed time)"
    computed = parse_ts(card["computed_at"])
    if now - computed > SCORECARD_STALE:
        line += f"; not current (computed {age(now - computed)} ago)"
    return line


def scorecard_lines(rows: object, now: datetime) -> list[str]:
    return [scorecard_line(r, now) for r in _rows(rows, "role_scorecards")]


def sections(snapshot: dict, cfg: dict, now: datetime) -> tuple[list[str], list[str], list[tuple]]:
    """The board lines and unread lines (never trimmed) and the trimmable sections, in priority
    order: the reader needs incidents and decisions first, merges and the open-PR list last. A section is
    ``(title, lines)`` or ``(title, lines, footer)``; its footer is never trimmed."""
    tz = zone(cfg)
    window = timedelta(hours=float(cfg["merge_window_hours"]))
    window_label = f"{float(cfg['merge_window_hours']):g} h"

    def when(value: str) -> str:
        return stamp(parse_ts(value), tz, now)

    unread = []
    for entry in snapshot.get("unread", []):
        if isinstance(entry, dict):
            unread.append(f"{entry.get('source', '?')}: {entry.get('reason', 'not read')}")
        else:
            unread.append(str(entry))
    named = {u.split(":", 1)[0].strip() for u in unread}
    # A factory's report always reads its flow health, incidents, cost and questions (skill scopes group 16).
    factory = "factory" in snapshot
    bound_sources = [("cards", True), ("prs", True), ("fleet", "fleet" in cfg),
                     ("incidents", bool(cfg.get("incidents")) or factory),
                     *((s, True) for s in FACTORY_SOURCES if factory and s != "incidents"),
                     ("overlaps", bool(cfg["register"])), ("rule_speed", bool(cfg["rules"])),
                     ("parked", bool(cfg["rules"]))]
    for source, bound in bound_sources:
        if bound and source not in snapshot and source not in named:
            unread.append(f"{source}: not in the snapshot; not read")
            named.add(source)
    gap = advisor_gap(snapshot["advisor"]) if "advisor" in snapshot and "advisor" not in named else None
    if gap:
        unread.append(f"advisor: {gap}")
        named.add("advisor")

    cards = snapshot.get("cards", [])
    by_id = {c["id"]: c for c in cards}
    prs = snapshot.get("prs", [])

    # Board: open cards by state, closed ones counted for the window only.
    counts: dict[str, int] = {}
    closed: dict[str, int] = {}
    for c in cards:
        state = c.get("state", "?")
        if card_is_open(c, cfg):
            counts[state] = counts.get(state, 0) + 1
        elif c.get("updated_at") and now - parse_ts(c["updated_at"]) <= window:
            closed[state] = closed.get(state, 0) + 1
    order = cfg["state_order"]
    ranked = lambda d: [s for s in order if s in d] + sorted(s for s in d if s not in order)  # noqa: E731
    board = " · ".join(f"{s} {counts[s]}" for s in ranked(counts)) or "no open cards"
    if closed:
        board += " · " + " · ".join(f"{s} {closed[s]} in {window_label}" for s in ranked(closed))
    open_prs = [p for p in prs if p.get("state") == "open"]
    gate = sorted((p for p in open_prs if pr_at_owner_gate(p, by_id, cfg)), key=lambda p: p.get("updated_at", ""))
    merged = sorted(
        (p for p in prs if p.get("state") == "merged" and p.get("merged_at") and now - parse_ts(p["merged_at"]) <= window),
        key=lambda p: p["merged_at"], reverse=True,
    )
    drafts = sum(1 for p in open_prs if p.get("draft"))
    board_lines = []
    # Only a reading that was read: one under Not read is never rendered, so it is never called healthy.
    if "flow_health" in snapshot and "flow_health" not in named:
        board_lines.append(flow_health_line(snapshot["flow_health"], now, tz))
    if "cards" in snapshot:
        board_lines.append(f"cards: {board}")
    if "prs" in snapshot:
        board_lines.append(f"PRs: {len(open_prs)} open ({drafts} draft) · {len(gate)} at the owner's gate · "
                           f"{len(merged)} merged in {window_label}")
    if snapshot.get("gate_mode"):
        board_lines.append(f"gate: {snapshot['gate_mode']}")
    cost = "" if "cost" in named else cost_line(snapshot.get("cost"))
    if cost:
        board_lines.append(cost)
    via = snapshot.get("read_via")
    if isinstance(via, dict) and via:
        # Only sources the snapshot carries: a source that was not read is named under Not read instead.
        read = [f"{k} ← {v}" for k, v in sorted(via.items()) if k in snapshot and k not in named]
        if read:
            board_lines.append("read via: " + " · ".join(read))

    out: list[tuple] = []
    # A source under Not read renders no section: "Incidents open: none" would be a guess.
    if "incidents" in snapshot and "incidents" not in named:
        out.append(("Incidents open", [
            incident_line(i, when) for i in sorted(snapshot.get("incidents") or [], key=lambda i: i["opened_at"])
        ]))
    if "questions" in snapshot and "questions" not in named:
        mine, count = question_parts(snapshot["questions"], now, when)
        out.append(("Open questions you may answer", mine, count))
    # What waits on a person, the programmes and the rulings read the platform, not the tracker, so a workspace
    # with no tracker gets them too. Each renders only when read.
    if "waiting" in snapshot and "waiting" not in named:
        out.append(("Waiting, by level", waiting_lines(snapshot["waiting"], now)))
    if "programmes" in snapshot and "programmes" not in named:
        out.append(("Programmes", programme_lines(snapshot["programmes"])))
    if "rulings" in snapshot and "rulings" not in named:
        out.append(("Newest rulings", ruling_lines(snapshot["rulings"], when)))
    if "advisor" in snapshot and "advisor" not in named:
        out.append(("Advisor", [advisor_line(snapshot["advisor"], when)]))
    # A factory with no scorecards gives no line (and no "none"); a failed read is under Not read.
    if snapshot.get("role_scorecards") and "role_scorecards" not in named:
        out.append(("Role scorecards", scorecard_lines(snapshot["role_scorecards"], now)))

    # A holder the snapshot names under Not read is unknown, which is not "nobody": omit the clause.
    holders_read = "holders" not in named

    def decision(label: str) -> list[str]:
        hits = sorted((c for c in cards if label in c.get("labels", []) and card_is_open(c, cfg)),
                      key=lambda c: c["updated_at"])
        who = lambda c: f", {c.get('delegate') or 'no delegate'}" if holders_read else ""  # noqa: E731
        return [f"{c['id']} {c.get('title', '')} ({c.get('state', '?')}{who(c)}) — "
                f"last update {when(c['updated_at'])}" for c in hits]

    if "cards" in snapshot:
        out.append((f"Waiting on the owner ({cfg['owner_label']})", decision(cfg["owner_label"])))
        out.append((f"Waiting on the architect ({cfg['architect_label']})", decision(cfg["architect_label"])))
        stuck_after = timedelta(hours=float(cfg["stuck_hours"]))
        stuck = sorted((c for c in cards if card_is_active(c, cfg) and now - parse_ts(c["updated_at"]) > stuck_after),
                       key=lambda c: c["updated_at"])
        out.append((f"Stuck (no update for {float(cfg['stuck_hours']):g} h)", [
            f"{c['id']} {c.get('title', '')} — {c.get('state', '?')} {age(now - parse_ts(c['updated_at']))}, "
            + (f"held by {c.get('delegate') or 'nobody'}" if holders_read else "holder not read") for c in stuck
        ]))

    # Each rules section renders only from a source that was read: a failed read is named under Not
    # read and never stands in as "serial pass" or "none".
    if "rule_speed" in snapshot and "rule_speed" not in named:
        out.append(("Rule speed (7 d)", rule_speed_lines(snapshot.get("rule_speed") or {})))
    if "parked" in snapshot and "parked" not in named:
        out.append(("Parked by the rules runner", [
            f"{x['item']} — {x.get('rule', '?')} failed: {x.get('reason', 'no reason recorded')}"
            + (f", parked {when(x['parked_at'])}" if x.get("parked_at") else "")
            for x in sorted(snapshot.get("parked", []), key=lambda x: x.get("parked_at", ""))
        ]))

    def pr_line(p: dict) -> str:
        card = f" ({p['card']})" if p.get("card") else ""
        return f"{p['repo']}#{p['number']} {p.get('title', '')}{card}"

    if "prs" in snapshot:
        out.append(("PRs at the owner's gate", [
            f"{pr_line(p)} — waiting {age(now - parse_ts(p['updated_at']))}" if p.get("updated_at") else pr_line(p)
            for p in gate
        ]))

    if "overlaps" in snapshot or cfg["register"]:
        out.append(("Overlapping work", [
            f"{o['a']} and {o['b']}" + (f" — {o['note']}" if o.get("note") else "")
            for o in snapshot.get("overlaps", [])
        ]))

    if "fleet" in snapshot or "fleet" in cfg:
        fleet = snapshot.get("fleet", {})
        seats = sorted(fleet.get("seats", []), key=lambda s: s["name"])
        tally: dict[str, int] = {}
        for s in seats:
            tally[s.get("status", "unknown")] = tally.get(s.get("status", "unknown"), 0) + 1
        lines = [("seats: " + " · ".join(f"{k} {v}" for k, v in sorted(tally.items()))) if seats else "seats: none read"]
        for s in seats:
            if s.get("status") == "available" and max(s.get("quota_5h") or 0, s.get("quota_week") or 0) < 90:
                continue
            quota = ", ".join(f"{label} {s[key]:g}%" for key, label in (("quota_5h", "5h"), ("quota_week", "week"))
                              if s.get(key) is not None)
            lines.append(f"{s['name']} {s.get('status', 'unknown')}" + (f" ({quota})" if quota else ""))
        for e in sorted(fleet.get("rail_errors", []), key=lambda e: e["at"], reverse=True):
            if now - parse_ts(e["at"]) <= window:
                lines.append(f"{when(e['at'])} rail {e.get('rail', '?')}: {e.get('message', '')}")
        out.append(("Fleet", lines))

    if "prs" in snapshot:
        rest = sorted((p for p in open_prs if p not in gate), key=lambda p: p.get("updated_at", ""))
        out.append(("Other open PRs", [
            f"{pr_line(p)} — {'draft' if p.get('draft') else 'ready'}"
            + (f", updated {when(p['updated_at'])}" if p.get("updated_at") else "")
            for p in rest
        ]))
        out.append((f"Merged in the last {window_label}", [f"{pr_line(p)} — {when(p['merged_at'])}" for p in merged]))
    return board_lines, unread, out


def _format(header: str, board: list[str], unread: list[str], secs: list[tuple], shown: list[int]) -> str:
    out = [header]
    out.extend(f"- {line}" for line in board)
    if unread:
        out.append("Not read (answer is partial):")
        out.extend(f"- {line}" for line in unread)
    for sec, n in zip(secs, shown):
        title, lines = sec[0], sec[1]
        footer = sec[2] if len(sec) > 2 else ""
        if not lines:
            out.append(f"{title}: none")
        else:
            out.append(f"{title}:")
            out.extend(f"- {line}" for line in lines[:n])
            if n < len(lines):
                out.append(f"- +{len(lines) - n} more (ask for the full list)")
        if footer:
            out.append(f"- {footer}")
    return "\n".join(out) + "\n"


def factory_lines(factory: object, first: bool = False) -> list[str]:
    """The answer's first line, naming the factory, its workspace and where it came from, and on a
    session's first answer the line that says how to change it (spec factory-context)."""
    if not isinstance(factory, dict) or not isinstance(factory.get("name"), str) or not factory["name"].strip():
        raise ValueError("'factory' must be a map with the factory's 'name'")
    source = factory.get("source")
    if source not in SOURCE_WORDS:
        raise ValueError(f"factory source {source!r} is not one of {sorted(SOURCE_WORDS)}")
    workspace = factory.get("workspace") or "?"
    lines = [f"Factory: {factory['name']} (workspace {workspace}; from {SOURCE_WORDS[source]})"]
    if first or factory.get("first"):
        lines.append(CHANGE_LINE)
    return lines


def render_all(snapshot: dict, now: datetime | None = None) -> str:
    """All of a person's factories: one section per factory, each that factory's own report from its
    own reads. Nothing is added across sections, so no figure here is a sum over factories."""
    factories = snapshot.get("factories")
    if not isinstance(factories, list) or not factories or not all(isinstance(f, dict) for f in factories):
        raise ValueError("'factories' must be a non-empty list of one snapshot per factory")
    mixed = sorted(set(snapshot) - ALL_FACTORIES_KEYS)
    if mixed:
        raise ValueError(f"'factories' cannot sit beside top-level sources {mixed}: one snapshot per factory, never merged")
    now = now or parse_ts(snapshot["generated_at"])
    top = snapshot.get("settings") or {}
    if not isinstance(top, dict):
        raise ValueError("'settings' must be a map of setting names to values")
    names = []
    parts = []
    for one in factories:
        factory_lines(one.get("factory"))  # each section names a real, settled factory
        name = one["factory"]["name"]
        if name in names:
            raise ValueError(f"factory {name!r} appears twice in 'factories'")
        names.append(name)
        own = {k: v for k, v in one.items() if k != "factory"}
        own.setdefault("generated_at", snapshot["generated_at"])
        own["settings"] = {**top, **(one.get("settings") or {}), "name": name}
        parts.append(f"== {name} ==\n" + render(own, config_from(own), now))
    workspace = snapshot.get("workspace") or factories[0]["factory"].get("workspace") or "?"
    head = [f"Factory: all yours, {len(factories)} (workspace {workspace}; from your request)"]
    if snapshot.get("first"):
        head.append(CHANGE_LINE)
    return "\n".join(head) + "\n" + "\n".join(parts)


def render(snapshot: dict, cfg: dict, now: datetime | None = None) -> str:
    if "factories" in snapshot:
        return render_all(snapshot, now)
    now = now or parse_ts(snapshot["generated_at"])
    cap = int(cfg["token_cap"])
    header = f"Factory status — {cfg['name']} — as of {as_of(now, zone(cfg))}"
    if "factory" in snapshot:
        # Never trimmed: the factory line comes first in every answer.
        header = "\n".join([*factory_lines(snapshot["factory"]), header])
    board, unread, secs = sections(snapshot, cfg, now)
    shown = [len(sec[1]) for sec in secs]
    text = _format(header, board, unread, secs, shown)
    # Trim from the lowest-priority section up; the header, board and unread lines never are.
    for idx in range(len(secs) - 1, -1, -1):
        while estimate_tokens(text) > cap and shown[idx] > 0:
            shown[idx] -= 1
            text = _format(header, board, unread, secs, shown)
    if estimate_tokens(text) > cap:
        raise ValueError(f"report is {estimate_tokens(text)} tokens even with every list trimmed; token_cap {cap}")
    return text


# --- the check-in (factory-without-architect group 8, rendered here by ruling Q3 A) ---------------

RECOMMENDED = "(recommended)"
# The kinds the check-in takes an answer to in the conversation; every other kind is given as its page (ruling Q2 A).
CHECKIN_ANSWERS = {"question": "a letter, and a reason if you like", "task": "done or cannot, with a note"}


def recommended_letter(question: dict) -> str | None:
    """The raiser's recommendation (ruling Q1 A): the option whose text says "(recommended)", else the question's
    ``default_letter``, else none."""
    for o in question.get("options") or []:
        if isinstance(o, dict) and RECOMMENDED in str(o.get("text", "")).lower():
            return str(o.get("letter"))
    letter = question.get("default_letter")
    return str(letter) if letter else None


def option_lines(question: dict) -> list[str]:
    """`A) <text>` per option, the recommended one first and marked."""
    options = [o for o in question.get("options") or [] if isinstance(o, dict) and o.get("letter")]
    if not options:
        return ["options not read"]
    best = recommended_letter(question)
    options.sort(key=lambda o: (str(o["letter"]) != best, str(o["letter"])))
    out = []
    for o in options:
        text = str(o.get("text", ""))
        if str(o["letter"]) == best and RECOMMENDED not in text.lower():
            text = f"{text} {RECOMMENDED}"
        out.append(f"{o['letter']}) {text}")
    return out


def page_url(base: object, path: str) -> str:
    if not isinstance(base, str) or not base.startswith(("https://", "http://")):
        raise ValueError("'platform_url' must be the portal address (PLATFORM_URL) to give a page")
    return base.rstrip("/") + "/" + path.lstrip("/")


def checkin_item(n: int, row: dict, questions: dict, base: object, now: datetime, when) -> list[str]:
    """One item of the check-in: its head line, then what answers it. A question shows its options (the
    recommendation first) and a task its instructions; both take an answer here. Every other kind is given as its
    page, or named where it is answered in the portal, and never answered in the conversation."""
    kind = kind_name(row.get("kind"))
    tail = [f"{row.get('level') or row.get('waits_on') or 'no'} level"]
    opened = _opened(row, now)
    if opened is not None:
        tail.append(f"open {age(opened)}")
    if row.get("due_at"):
        tail.append(f"due {when(row['due_at'])}")
    if row.get("overdue") is True:
        tail.append("overdue")
    head = " ".join(x for x in (kind, item_ref(row), str(row.get("title") or "")) if x)
    out = [f"{n}. {head} — {', '.join(tail)}"]
    answer = row.get("answer") if isinstance(row.get("answer"), dict) else {}
    if kind == "question":
        out.extend(f"   {line}" for line in option_lines(questions.get(str(row.get("id")), {})))
    elif kind == "task":
        if row.get("instructions"):
            out.append(f"   {row['instructions']}")
        if row.get("detail"):
            out.append(f"   reopened: {row['detail']}")
        if answer.get("action"):  # the item names its own closing action: `approval.step.answer` or `approval.task.answer`
            out.append(f"   closes with: {answer['action']}")
    elif row.get("detail"):  # a secret's use
        out.append(f"   {row['detail']}")
    if kind in CHECKIN_ANSWERS:
        out.append(f"   answer: {CHECKIN_ANSWERS[kind]}")
    elif answer.get("how") == "page" and answer.get("path"):
        out.append(f"   page: {page_url(base, str(answer['path']))}")
    else:
        pr = row.get("pr") or {}
        where = f"{pr['repo']}#{pr['number']}" if isinstance(pr, dict) and pr.get("repo") else ""
        card = (row.get("card") or {}).get("key") if isinstance(row.get("card"), dict) else None
        named = " on ".join(x for x in (where, card) if x)
        out.append("   answered in the portal" + (f": {named}" if named else "") + "; not here")
    return out


def readback_lines(answered: object, waiting_ids: set[str] | None) -> list[str]:
    """What the person answered this session, as the platform confirmed it: a question is answered only when the
    action's result says answered with that letter and a fresh read no longer lists it; a task only when the result
    carries its outcome and the fresh read no longer lists it (``waiting_ids`` None: no fresh read, so nothing is
    confirmed). A refusal is given in the platform's words."""
    out = []
    for a in _rows(answered, "answered"):
        kind = kind_name(a.get("kind"))
        still = waiting_ids is None or str(a.get("id")) in waiting_ids
        result = a.get("result") if isinstance(a.get("result"), dict) else {}
        if kind == "question":
            name = " ".join(x for x in (a.get("card"), a.get("label")) if x) or "the question"
            if a.get("refused"):
                out.append(f"refused: {a['refused']}; {name} is still open")
            elif result.get("changed") is False and result.get("already_answered"):
                out.append(f"{name} already answered {result['already_answered']}; yours is kept as a comment only")
            elif result.get("status") == "answered" and result.get("answer") == a.get("letter") and not still:
                reason = f", reason kept: {a['reason']}" if a.get("reason") else ""
                out.append(f"Answered {a.get('letter')} on {name}{reason}")
            else:
                out.append(f"{name}: not confirmed answered")
        elif kind == "task":
            name = f"task {a.get('title') or a.get('id')}"
            if a.get("refused"):
                out.append(f"refused: {a['refused']}; {name} is still open")
            elif result.get("status") == a.get("outcome") and a.get("outcome") in ("done", "cannot") and not still:
                out.append(f"Closed {name}: {a['outcome']}" + (f", note: {a['note']}" if a.get("note") else ""))
            else:
                out.append(f"{name}: not confirmed closed")
        else:
            raise ValueError(f"the check-in answers a question or a task, not {kind!r}")
    return out


def render_checkin(snapshot: dict, cfg: dict, now: datetime | None = None) -> str:
    """The check-in's list (`list` kind `waiting` for the settled factory, oldest first) and its read-back. With the
    people queue switched off for the workspace it says so and lists the questions alone; a waiting read that failed
    otherwise lists nothing. Nothing waiting says so, naming the factory."""
    now = now or parse_ts(snapshot["generated_at"])
    tz = zone(cfg)
    when = lambda v: stamp(parse_ts(v), tz, now)  # noqa: E731
    factory = snapshot.get("factory")
    out = factory_lines(factory)
    unread = {e.get("source"): e.get("reason", "not read") for e in snapshot.get("unread", []) if isinstance(e, dict)}
    questions = {str(q.get("id")): q for q in _rows(snapshot.get("questions", []), "questions")}
    reads = []
    if snapshot.get("people_queue") == "off":
        out.append("The people queue is not switched on for this workspace, so only questions were read.")
        if "questions" in unread or "questions" not in snapshot:
            out.append(f"questions could not be read ({unread.get('questions') or 'not in the snapshot'}); nothing is listed.")
            rows = None
        else:
            rows = [{**q, "kind": "question", "level": q.get("answer_role"),
                     "title": f"{q.get('label', '')}: {q.get('question', '')}".strip(": ")}
                    for q in sorted(questions.values(), key=lambda q: q.get("opened_at") or "")]
            reads.append("list kind questions")
            if not rows:
                out.append("No question is waiting on you.")
    elif "waiting" in unread or "waiting" not in snapshot:
        out.append(f"what waits on you could not be read ({unread.get('waiting') or 'not in the snapshot'}); "
                   "nothing is listed.")
        rows = None
    else:
        rows = sorted(_rows(snapshot["waiting"], "waiting"), key=lambda r: (r.get("opened_at") or "", str(r.get("id", ""))))
        reads.append("list kind waiting")
        if any(r.get("kind") == "question" for r in rows):
            reads.append("list kind questions")
        if not rows:
            out.append(f"Nothing waits on you in {factory['name']}.")
    for n, row in enumerate(rows or [], 1):
        out.extend(checkin_item(n, row, questions, snapshot.get("platform_url"), now, when))
    if snapshot.get("answered"):
        out.append("Read back:")
        fresh = None if rows is None else {str(r.get("id")) for r in rows}
        out.extend(f"- {line}" for line in readback_lines(snapshot["answered"], fresh))
    out.append(f"({', '.join(reads + [stamp(now, tz, now)])})")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("render", "flow", "checkin"),
                    help="render: the report; flow: the short answer on the factory's flow health and incidents; "
                         "checkin: what waits on the person, and the read-back of their answers")
    ap.add_argument("--snapshot", help="snapshot JSON file (default: stdin); its optional 'settings' overlay the defaults")
    ap.add_argument("--now", help="ISO time to report at (default: the snapshot's generated_at)")
    args = ap.parse_args(argv)
    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8") if args.snapshot else sys.stdin.read())
    now = parse_ts(args.now) if args.now else None
    try:
        cfg = config_from(snapshot)
        renderer = {"flow": render_flow, "checkin": render_checkin}.get(args.command, render)
        sys.stdout.write(renderer(snapshot, cfg, now))
    except (KeyError, ValueError) as exc:
        print(f"status: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
