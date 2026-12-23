#!/usr/bin/env python3
"""Rolling-wave planning for factory-spec: which `tasks.md` groups to file now, the parent card's
checklist, and the stale paths in a placeholder card. Stdlib only, no network, no tracker: it reads
text and answers with text, so the skill's filing steps stay the tracker's own calls.

An OpenSpec group in `tasks.md` is a `## N. Title` heading. Under it, optional lines:

    Needs: 1, 3        (real prerequisites: group numbers; `none` or no line = no prerequisite)
    Touches: path/a.py, table:boards   (surfaces it changes: file, function, table or migration)

A spec-kit `tasks.md` (`## Phase N: ...` headings) is read as phases instead: Setup and
Foundational need nothing and go first, because they block every story; each user-story phase
needs both and is ordered by its priority (P1, P2, ...); any later phase (Polish) needs every story.
A phase's task ids (`T012`) come with it, for the parent's checklist and the wave card.

A group the owner wants held is marked `<!-- group-hold: <condition> (<who>, <date>) -->` on its
checklist line in the parent card (or on its `## N.` heading in tasks.md). ``plan`` never files a
held group and says which and why; a feature whose unfiled groups are all held (or wait on one)
files nothing and reports `waiting-on-owner`. The parent also carries a `wave_size: N` line, the
value it resolved (a number or `all`), which ``plan`` uses when no `--wave-size` is given.

``python3 waves.py plan <tasks.md> --filed 1,2,3 --merged 1,2 [--wave-size 3|all] [--parent FILE]
[--report]`` or ``plan --record FILE [--parent-id CARD] [--wave-size N] [--report]`` (the programme record's
group states, needs and holds in place of tasks.md) prints the groups to file now as JSON (held groups and the waiting state go to stderr;
`--report` prints `{"file", "held", "status"}` instead); ``checklist <tasks.md> [--filed 1,2]
[--merged 1] [--parent FILE]`` prints the parent's checklist, holds carried over; ``stale <description-file> --root <checkout>`` lists the paths the card names that no
longer exist on that checkout; ``adapt <plan.json> --findings <findings.json>`` applies Next wave's
Adapt step to the picked groups and prints the groups still to file and the block's `Adapted:`,
`Already built:` and `Revise:` lines."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_WAVE_SIZE = 3
GROUP_RE = re.compile(r"^## (\d+)\.\s+(.+?)\s*$")
PHASE_RE = re.compile(r"^## Phase (\d+):\s*(.+?)\s*$")
TASK_RE = re.compile(r"^\s*- \[[ xX]\] (T\d+)\b")
HOLD_RE = re.compile(r"<!--\s*group-hold:\s*(.*?)\s*-->")
# The tracker may return the checklist number with its dot escaped (`8\.`) and the marker as `*`.
CHECK_LINE_RE = re.compile(r"^\s*[-*] \[[ xX]\] (\d+)\\?\.")
WAVE_SIZE_LINE_RE = re.compile(r"^\s*wave_size:\s*(\S+)\s*$", re.M | re.I)
STATUS_WAITING = "waiting-on-owner"
PRIORITY_RE = re.compile(r"\(Priority: P(\d+)\)")
PATH_RE = re.compile(r"`([A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)+)`")


def _numbers(text: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", text)]


def parse_groups(tasks_md: str) -> list[dict]:
    """The numbered groups of a tasks.md, in filing order, each with its prerequisites and
    surfaces. A spec-kit tasks.md (Phase headings) is read by ``parse_speckit_phases``."""
    if any(PHASE_RE.match(line) for line in tasks_md.splitlines()):
        return parse_speckit_phases(tasks_md)
    groups: list[dict] = []
    for line in tasks_md.splitlines():
        m = GROUP_RE.match(line)
        if m:
            hold = HOLD_RE.search(m.group(2))
            title = HOLD_RE.sub("", m.group(2)).strip()
            groups.append({"num": int(m.group(1)), "title": title, "needs": [], "touches": [],
                           "hold": hold.group(1) if hold else ""})
        elif groups and line.lower().startswith("needs:"):
            groups[-1]["needs"] = _numbers(line.split(":", 1)[1])
        elif groups and line.lower().startswith("touches:"):
            groups[-1]["touches"] = [s.strip() for s in line.split(":", 1)[1].split(",") if s.strip()]
    return groups


def parse_speckit_phases(tasks_md: str) -> list[dict]:
    """spec-kit phases as groups: Setup and Foundational first with no prerequisite, the user
    stories after them by priority (each needing Setup and Foundational, so stories spec-kit marks
    parallel can share a wave), any other phase last, needing every story."""
    phases: list[dict] = []
    for line in tasks_md.splitlines():
        m = PHASE_RE.match(line)
        if m:
            title = m.group(2)
            pri = PRIORITY_RE.search(title)
            if re.match(r"(setup|foundational)\b", title, re.I):
                kind = "base"
            elif pri or re.match(r"user story\b", title, re.I):
                kind = "story"
            else:
                kind = "tail"
            hold = HOLD_RE.search(title)
            title = HOLD_RE.sub("", title).strip()
            phases.append({"num": int(m.group(1)), "title": title, "needs": [], "touches": [],
                           "hold": hold.group(1) if hold else "",
                           "tasks": [], "kind": kind, "priority": int(pri.group(1)) if pri else 99})
            continue
        t = TASK_RE.match(line)
        if t and phases:
            phases[-1]["tasks"].append(t.group(1))
        elif phases and line.lower().startswith("touches:"):
            phases[-1]["touches"] = [x.strip() for x in line.split(":", 1)[1].split(",") if x.strip()]
    base = [p for p in phases if p["kind"] == "base"]
    stories = sorted((p for p in phases if p["kind"] == "story"), key=lambda p: (p["priority"], p["num"]))
    tail = [p for p in phases if p["kind"] == "tail"]
    for p in stories:
        p["needs"] = [b["num"] for b in base]
    for p in tail:
        p["needs"] = [b["num"] for b in base] + [x["num"] for x in stories]
    return base + stories + tail


def task_span(group: dict) -> str:
    """A phase's task ids as the card names them: `T012–T018`, one id alone, or empty."""
    ids = group.get("tasks") or []
    if not ids:
        return ""
    return ids[0] if len(ids) == 1 else f"{ids[0]}–{ids[-1]}"


def parse_wave_size(value: "str | int | None") -> "int | None":
    """The `wave_size` setting: a positive number, or "all" (None: no cap, every ready group is
    filed at once). Empty means the default. Anything else is refused, never guessed."""
    if value is None or str(value).strip() == "":
        return DEFAULT_WAVE_SIZE
    text = str(value).strip().lower()
    if text == "all":
        return None
    if text.isdigit() and int(text) > 0:
        return int(text)
    raise ValueError(f"wave_size must be a positive number or 'all', not {value!r}")


def parse_parent(text: str) -> tuple[dict[int, str], "str | None"]:
    """From the parent card's description: each held group's condition (the `group-hold` marker on
    its checklist line, by group number) and the `wave_size:` line's value (None when absent)."""
    holds: dict[int, str] = {}
    for line in text.splitlines():
        m, h = CHECK_LINE_RE.match(line), HOLD_RE.search(line)
        if m and h:
            holds[int(m.group(1))] = h.group(1)
    size = WAVE_SIZE_LINE_RE.search(text)
    return holds, (size.group(1) if size else None)


def apply_holds(groups: list[dict], holds: dict[int, str]) -> list[dict]:
    """Holds read from the parent card win over any on the tasks.md heading."""
    for g in groups:
        if g["num"] in holds:
            g["hold"] = holds[g["num"]]
    return groups


def plan_report(groups: list[dict], filed: set[int], merged: set[int],
                wave_size: "int | None" = DEFAULT_WAVE_SIZE) -> dict:
    """``plan_wave`` plus what it skipped: the unfiled held groups with their conditions, and a
    status. `waiting-on-owner` means nothing is picked or in flight and every group still to file
    is held or waits (through `Needs:`) on a held group, so only the owner can move it on."""
    held = [{"num": g["num"], "title": g["title"], "condition": g["hold"]}
            for g in groups if g.get("hold") and g["num"] not in filed and g["num"] not in merged]
    picked = plan_wave(groups, filed, merged, wave_size)
    status = "ok"
    unfiled = [g for g in groups if g["num"] not in filed and g["num"] not in merged]
    open_children = [g for g in groups if g["num"] in filed and g["num"] not in merged]
    if held and unfiled and not picked and not open_children:
        blocked = {h["num"] for h in held}
        grew = True
        while grew:
            grew = False
            for g in unfiled:
                if g["num"] not in blocked and blocked.intersection(g["needs"]):
                    blocked.add(g["num"])
                    grew = True
        if all(g["num"] in blocked for g in unfiled):
            status = STATUS_WAITING
    return {"file": picked, "held": held, "status": status}


def plan_wave(groups: list[dict], filed: set[int], merged: set[int],
              wave_size: "int | None" = DEFAULT_WAVE_SIZE) -> list[dict]:
    """The groups to file now: not yet filed, not held, every prerequisite merged, at most ``wave_size`` open
    children in all (open = filed and not merged; None means "all", no cap), and no surface shared
    with an open child or with a group picked in this wave (those wait until the other has merged)."""
    open_children = [g for g in groups if g["num"] in filed and g["num"] not in merged]
    room = len(groups) if wave_size is None else wave_size - len(open_children)
    in_flight = {s for g in open_children for s in g["touches"]}
    picked: list[dict] = []
    for g in groups:
        if room <= 0:
            break
        if g["num"] in filed or g.get("hold") or any(n not in merged for n in g["needs"]):
            continue
        if in_flight.intersection(g["touches"]):
            continue
        picked.append(g)
        in_flight.update(g["touches"])
        room -= 1
    return picked


def checklist(groups: list[dict], filed: set[int] = frozenset(), merged: set[int] = frozenset()) -> list[str]:
    """One line per group for the parent card: a placeholder is `[ ]` with no card, a filed group
    names no acceptance criteria here either (its own card holds them), a merged one is `[x]`."""
    lines = []
    for g in groups:
        mark = "x" if g["num"] in merged else " "
        state = "" if g["num"] not in filed or g["num"] in merged else " (filed)"
        span = f" — {task_span(g)}" if task_span(g) else ""
        hold = f" <!-- group-hold: {g['hold']} -->" if g.get("hold") and mark == " " else ""
        lines.append(f"- [{mark}] {g['num']}. {g['title']}{span}{state}{hold}")
    return lines


def named_paths(description: str) -> list[str]:
    return list(dict.fromkeys(PATH_RE.findall(description)))


def stale_paths(description: str, root: Path) -> list[str]:
    """Backticked paths in a card that no longer exist under ``root`` (current main's checkout)."""
    return [p for p in named_paths(description) if not (root / p).exists()]


def rewrite_paths(description: str, moved: dict[str, str]) -> str:
    """Replace each moved path (old -> new) in a description; nothing else is touched."""
    for old, new in moved.items():
        description = description.replace(f"`{old}`", f"`{new}`")
    return description


KEYWORD_ONLY = "the register answered keyword-only, so its matches are weaker"


def adapt_wave(picked: list[dict], findings: dict) -> dict:
    """Next wave's Adapt step (SWC-25796): apply what the agent found about each picked group against
    what the earlier waves built and current `main`, before anything is filed. ``findings`` maps a
    group number to ``{built_by, register, stale, moved, changes, revise}``:

    * `built_by` (a Done card or merged PR that already delivers the group): file nothing for it, and
      say so on an `Already built: group <n> — <ref>` line.
    * `revise` (a difference that changes what the group delivers, or its order): file nothing; one
      `Revise:` line carries every such group, since the block takes the field once.
    * `stale` (paths the group's text names that `main` no longer has, from ``stale``): each must have
      its new home in `moved`, or the group cannot be detailed against `main` and is a revise.
    * `moved` (old path -> new path) and `changes` (small differences fixed in the card's text): the
      group is filed, adapted, with an `Adapted: group <n> — <what changed>` line.
    * `register: "keyword-only"` (the feature register answered with its embeddings off): whatever the
      outcome, the group's `Adapted:` line says so, since its register matches are weaker.

    A group with no finding is filed as planned. Returns ``{"file", "groups", "lines"}``: the groups
    to file, each outcome by group, and the block lines in the order Already built, Adapted, Revise.
    The judgment of small against material stays the agent's; this applies and formats it. Pure."""
    keyed = {str(k): v for k, v in (findings or {}).items()}
    to_file, outcomes, built, adapted, revise = [], [], [], [], []
    for g in picked:
        f = keyed.get(str(g["num"])) or {}
        moved = dict(f.get("moved") or {})
        lost = [p for p in f.get("stale") or [] if p not in moved]
        why = (f.get("revise") or "").strip()
        if lost and not why:
            why = "%s gone from main, new home not found" % ", ".join(f"`{p}`" for p in lost)
        note = [KEYWORD_ONLY] if str(f.get("register") or "").strip() == "keyword-only" else []
        if f.get("built_by"):
            outcome = "already-built"
            built.append(f"Already built: group {g['num']} — {str(f['built_by']).strip()}")
        elif why:
            outcome = "revise"
            revise.append(f"group {g['num']} — {why}")
        elif moved or f.get("changes"):
            outcome = "adapted"
            what = [f"`{o}` is now `{n}`" for o, n in moved.items()] + [str(c).strip() for c in f.get("changes") or []]
            to_file.append({**g, "moved": moved, "adapted": what})
            note = what + note
        else:
            outcome = "as-planned"
            to_file.append(g)
        if note:
            adapted.append(f"Adapted: group {g['num']} — {'; '.join(note)}")
        outcomes.append({"num": g["num"], "title": g.get("title", ""), "outcome": outcome})
    lines = built + adapted + ([f"Revise: {'; '.join(revise)}"] if revise else [])
    return {"file": to_file, "groups": outcomes, "lines": lines}


def record_groups(record: object, parent: str = "") -> tuple[list[dict], "str | None", dict]:
    """The groups of a programme record (the `list` kind `programmes` answer) as ``plan`` reads
    them, with the record's `wave_size` and the filed/merged sets. ``record`` is one record or a
    list of them (then ``parent`` picks the one whose parent is the card). Group state decides:
    `merged` is merged, `filed` is open, `held` is held, `planned` is ready to file."""
    if isinstance(record, dict) and isinstance(record.get("programmes"), list):
        record = record["programmes"]
    if isinstance(record, list):
        found = [r for r in record if isinstance(r, dict) and parent and str(r.get("parent")) == parent]
        if len(found) != 1:
            raise ValueError(f"no single programme record has parent {parent!r}")
        record = found[0]
    if not isinstance(record, dict) or not isinstance(record.get("groups"), list):
        raise ValueError("a programme record has a groups list")
    groups, filed, merged = [], set(), set()
    for g in sorted(record["groups"], key=lambda x: int(x["number"])):
        num = int(g["number"])
        state = g.get("state") or ("held" if g.get("hold") else "planned")
        if state not in ("planned", "held", "filed", "merged"):
            raise ValueError(f"group {num} has state {state!r}")
        if state in ("filed", "merged"):
            filed.add(num)
        if state == "merged":
            merged.add(num)
        groups.append({"num": num, "title": g.get("title", ""), "needs": [int(n) for n in g.get("needs") or []],
                       "touches": [], "hold": (g.get("hold") or "held") if state == "held" else ""})
    size = record.get("wave_size")
    return groups, (None if size is None else str(size)), {"filed": filed, "merged": merged}


def _set(arg: str) -> set[int]:
    return set(_numbers(arg or ""))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "checklist"):
        p = sub.add_parser(name)
        p.add_argument("tasks", nargs="?" if name == "plan" else None,
                       help="the change's tasks.md (plan with --record needs none)")
        p.add_argument("--filed", default="")
        p.add_argument("--merged", default="")
        if name == "plan":
            p.add_argument("--wave-size", default=None,
                           help='a number, or "all" (default: the parent card\'s wave_size line, else 3)')
            p.add_argument("--report", action="store_true", help="print the file/held/status report")
            p.add_argument("--record", help="the programme record as JSON (`list` kind `programmes`): plan from its "
                           "group states, needs and holds, not from tasks.md or the checklist")
            p.add_argument("--parent-id", default="", help="with --record holding a list: the card the record belongs to")
        p.add_argument("--parent", help="the parent card's description: its group-hold markers and wave_size line")
    s = sub.add_parser("stale")
    s.add_argument("description")
    s.add_argument("--root", required=True)
    d = sub.add_parser("adapt")
    d.add_argument("plan", help="the `plan --report` output (or its `file` list) as JSON")
    d.add_argument("--findings", required=True, help="JSON: group number -> {built_by, register, stale, moved, changes, revise}")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "adapt":
            planned = json.loads(Path(a.plan).read_text(encoding="utf-8"))
            picked = planned.get("file") if isinstance(planned, dict) else planned
            findings = json.loads(Path(a.findings).read_text(encoding="utf-8"))
            if (not isinstance(picked, list) or not isinstance(findings, dict)
                    or not all(isinstance(g, dict) and "num" in g for g in picked)
                    or not all(isinstance(v, dict) for v in findings.values())):
                raise ValueError("adapt reads a list of groups (or a report) and a findings object of objects")
            print(json.dumps(adapt_wave(picked, findings)))
            return 0
        if a.cmd == "stale":
            text = Path(a.description).read_text(encoding="utf-8")
            print(json.dumps(stale_paths(text, Path(a.root))))
            return 0
        if a.cmd == "plan" and a.record:
            groups, rec_size, sets = record_groups(json.loads(Path(a.record).read_text(encoding="utf-8")), a.parent_id)
            size = parse_wave_size(a.wave_size if a.wave_size is not None else rec_size)
            report = {"source": "record", **plan_report(groups, sets["filed"], sets["merged"], size)}
            print(json.dumps(report if a.report else report["file"]))
            if not a.report:
                for h in report["held"]:
                    print(f"held: group {h['num']} ({h['title']}) until {h['condition']}", file=sys.stderr)
                if report["status"] == STATUS_WAITING:
                    print(STATUS_WAITING, file=sys.stderr)
            return 0
        if not a.tasks:
            raise ValueError("plan needs tasks.md or --record")
        groups = parse_groups(Path(a.tasks).read_text(encoding="utf-8"))
        parent_size = None
        if a.parent:
            holds, parent_size = parse_parent(Path(a.parent).read_text(encoding="utf-8"))
            apply_holds(groups, holds)
        filed, merged = _set(a.filed) | _set(a.merged), _set(a.merged)
        if a.cmd == "plan":
            size = parse_wave_size(a.wave_size if a.wave_size is not None else parent_size)
            report = plan_report(groups, filed, merged, size)
            if a.report:
                print(json.dumps(report))
            else:
                print(json.dumps(report["file"]))
                for h in report["held"]:
                    print(f"held: group {h['num']} ({h['title']}) until {h['condition']}", file=sys.stderr)
                if report["status"] == STATUS_WAITING:
                    print(STATUS_WAITING, file=sys.stderr)
        else:
            print("\n".join(checklist(groups, filed, merged)))
    except (OSError, ValueError) as e:
        print(f"waves.py: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
