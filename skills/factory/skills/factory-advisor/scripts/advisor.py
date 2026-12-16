#!/usr/bin/env python3
"""The factory advisor's deterministic steps (openspec factory-advisor, task 11.1): which reads a run makes, which
findings it answers, and the record calls its proposals become. The judgement (what to propose, in plain words) is
the agent's; everything this script decides is decided from the pack's numbers and keys, never from its text.

    python3 scripts/advisor.py plan   --run <run.json>
    python3 scripts/advisor.py record --run <run.json> --drafts <drafts.json>

``run.json`` is what the run was started with and what its first reads answered::

    {"factory": {"id": "<uuid>", "name": "<name>"},       # the run's factory: the only one read or written
     "run_id": "<uuid>" | null,                            # the advisor run, when the run names one
     "pack": {"orchestrator_id": "<uuid>", "pack": {...} | null},   # advisor.pack.get's answer
     "proposals": [{"key": "...", "state": "open", ...}],  # advisor.proposals.list's rows (optional)
     "signals": ["<signal name>", ...],                    # the health read's signal names (optional)
     "chosen_apps": []}                                    # group 12; none chosen until then

``plan`` prints the calls the run makes (every one names the run's factory) and one proposal skeleton per
answered finding: the largest findings first, at most ``MAX_PROPOSALS``. A finding with an open proposal on the
same finding is answered with that proposal's key, a refresh. ``record`` checks the agent's drafts against the
plan and prints one ``advisor.proposal.record`` call per draft. Any bad draft refuses the whole batch, so nothing
half-recorded follows a mistake (fail closed).

Text inside the pack (a finding's title, reason or any other sample) is never parsed for what to do: this script
reads only keys, counts and references. Stdlib only. Exit 0 with JSON on stdout; 2 with the reason on stderr.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MAX_PROPOSALS = 5           # the proposal's "at most five proposals" a run
RECORDS_PER_FINDING = 3     # records read behind each answered finding
EVIDENCE_PRS = 3            # pull requests cited beside the finding
CHANGE_KINDS = ("setting", "card")
RECORD = "advisor.proposal.record"
# The input rules of advisor.proposal.record (swarm-hub apps/portal/lib/actions/defs/advisor.ts).
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/=@-]{0,199}$")
SIGNAL_RE = re.compile(r"^[a-z][a-z0-9-]*(\.[a-z0-9-]+)*$")
REPOSITORY_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
PR_RE = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#([1-9][0-9]{0,8})$")
CARD_RE = re.compile(r"^[A-Z][A-Z0-9]{0,9}-[1-9][0-9]{0,8}$")
ACTION_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){1,3}$")
TITLE_MAX, PROBLEM_MAX, CARD_TITLE_MAX, CARD_DESCRIPTION_MAX = 200, 2000, 200, 20000
DRAFT_KEYS = {"finding", "key", "title", "problem", "expectedSignal", "setting", "card"}


class Refused(Exception):
    """The run file or a draft breaks a rule; nothing is recorded."""


def _load(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise Refused(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    except json.JSONDecodeError as exc:
        raise Refused(f"{path}: not valid JSON ({exc.msg} at line {exc.lineno})") from exc


def _call(tool: str, action: str, factory: str, kind: str | None = None, **inputs: object) -> dict:
    out: dict = {"tool": tool}
    if kind:
        out["kind"] = kind
    out.update({"action": action, "factory": factory, "input": inputs})
    return out


def proposal_key(finding_key: str, change: str) -> str:
    """A proposal's key: the finding's key and the kind of change (design §2), within the key's 200 characters."""
    return f"{finding_key[:200 - len(change) - 1]}:{change}"


def _factory(run: dict) -> str:
    factory = (run.get("factory") or {}).get("id") if isinstance(run.get("factory"), dict) else None
    if not isinstance(factory, str) or not UUID_RE.match(factory):
        raise Refused("run: factory.id must be the run's factory id (a uuid)")
    return factory


def _findings(run: dict, factory: str) -> list[dict]:
    answer = run.get("pack")
    if not isinstance(answer, dict):
        raise Refused("run: pack must be advisor.pack.get's answer")
    # A pack of another factory is not this run's evidence: refuse it rather than reason from it.
    if answer.get("orchestrator_id") != factory:
        raise Refused("run: the pack is not the run's factory's; read advisor.pack.get with the run's orchestratorId")
    pack = answer.get("pack")
    if pack is None:
        return []
    if not isinstance(pack, dict) or not isinstance(pack.get("findings", []), list):
        raise Refused("run: pack.findings must be a list")
    out = []
    for f in pack.get("findings", []):
        if not isinstance(f, dict) or not isinstance(f.get("key"), str) or not KEY_RE.match(f["key"]):
            raise Refused("run: every finding has a key in the proposal key's alphabet")
        if isinstance(f.get("count"), bool) or not isinstance(f.get("count"), int):
            raise Refused(f"run: finding {f['key']} has no count")
        out.append(f)
    return out


def _open_proposals(run: dict) -> dict[str, str]:
    """{key: key} of the factory's open proposals, from the proposals read and the pack's past_proposals."""
    rows = list(run.get("proposals") or [])
    pack = (run.get("pack") or {}).get("pack") or {}
    rows += list(pack.get("past_proposals") or []) if isinstance(pack, dict) else []
    return {r["key"]: r["key"] for r in rows
            if isinstance(r, dict) and r.get("state") == "open" and isinstance(r.get("key"), str)}


def _open_for(finding_key: str, open_keys: dict[str, str]) -> str | None:
    """The open proposal that answers this finding (its key is the finding's plus one kind of change)."""
    for change in CHANGE_KINDS:
        if proposal_key(finding_key, change) in open_keys:
            return proposal_key(finding_key, change)
    return None


def _record_reads(finding: dict, factory: str) -> list[dict]:
    """The reads behind one finding: its cards and pull requests by their reference, at most RECORDS_PER_FINDING.
    A reference that is not a card key or an owner/repo#n is not read."""
    calls = []
    for ref in finding.get("refs") or []:
        if len(calls) >= RECORDS_PER_FINDING or not isinstance(ref, dict) or not isinstance(ref.get("id"), str):
            continue
        if ref.get("kind") == "card" and CARD_RE.match(ref["id"]):
            calls.append(_call("get", "work.get", factory, "work", key=ref["id"]))
        elif ref.get("kind") == "pull_request" and (m := PR_RE.match(ref["id"])):
            calls.append(_call("get", "prs.get", factory, "prs", repo=m.group(1), number=int(m.group(2))))
    return calls


def plan(run: dict) -> dict:
    factory = _factory(run)
    findings = _findings(run, factory)
    open_keys = _open_proposals(run)
    calls = [_call("list", "advisor.pack.get", factory, "advisor_pack", orchestratorId=factory),
             _call("list", "advisor.proposals.list", factory, "advisor_proposals", orchestratorId=factory)]
    if findings:
        calls.append(_call("list", "flow.health", factory, "flow_health", factory_id=factory))
    ranked = sorted(findings, key=lambda f: (-f["count"], -int(f.get("affected") or 0), f["key"]))
    answered, proposals = ranked[:MAX_PROPOSALS], []
    for f in answered:
        calls.extend(_record_reads(f, factory))
        refresh = _open_for(f["key"], open_keys)
        prs = [r["id"] for r in f.get("refs") or []
               if isinstance(r, dict) and r.get("kind") == "pull_request" and isinstance(r.get("id"), str)
               and PR_RE.match(r["id"])][:EVIDENCE_PRS]
        proposals.append({
            "finding": f["key"],
            "count": f["count"],
            "keys": [refresh] if refresh else [proposal_key(f["key"], c) for c in CHANGE_KINDS],
            "refresh": refresh is not None,
            "evidence": [{"kind": "finding", "id": f["key"]}] + [{"kind": "pull_request", "id": p} for p in prs],
        })
    return {
        "factory": factory,
        "run_id": run.get("run_id"),
        "chosen_apps": list(run.get("chosen_apps") or []) or "none chosen",
        "calls": calls,
        "proposals": proposals,
        "not_answered": [f["key"] for f in ranked[MAX_PROPOSALS:]],
    }


def _text(draft: dict, field: str, limit: int, where: str) -> str:
    value = draft.get(field)
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise Refused(f"{where}: {field} is 1 to {limit} characters")
    return value


def _change(draft: dict, where: str) -> tuple[str, dict]:
    if ("setting" in draft) == ("card" in draft):
        raise Refused(f"{where}: a proposal is one setting change or one card")
    if "setting" in draft:
        s = draft["setting"]
        if not isinstance(s, dict) or set(s) - {"action", "input", "against"}:
            raise Refused(f"{where}: setting holds action, input and optionally against")
        if not isinstance(s.get("action"), str) or not ACTION_RE.match(s["action"]) or not isinstance(s.get("input"), dict):
            raise Refused(f"{where}: setting names an action and carries its input")
        # The advisor's own actions are never a proposal's change: it records, it never applies or dismisses.
        if s["action"].startswith("advisor."):
            raise Refused(f"{where}: a setting proposal cannot name {s['action']}")
        if "against" in s and not isinstance(s["against"], dict):
            raise Refused(f"{where}: against is the value the proposal was written against, as the input's fields")
        return "setting", s
    c = draft["card"]
    if not isinstance(c, dict) or set(c) != {"title", "description", "repository"}:
        raise Refused(f"{where}: card holds title, description and repository")
    _text(c, "title", CARD_TITLE_MAX, where + " card")
    _text(c, "description", CARD_DESCRIPTION_MAX, where + " card")
    if not isinstance(c["repository"], str) or not REPOSITORY_RE.match(c["repository"]):
        raise Refused(f"{where}: card names its repository as owner/name")
    return "card", c


def record(run: dict, drafts: object) -> dict:
    planned = plan(run)
    by_finding = {p["finding"]: p for p in planned["proposals"]}
    signals = run.get("signals")
    if not isinstance(drafts, list):
        raise Refused("drafts: a list of proposals")
    calls, seen = [], set()
    for i, draft in enumerate(drafts):
        where = f"draft {i + 1}"
        if not isinstance(draft, dict):
            raise Refused(f"{where}: a proposal is an object")
        extra = sorted(set(draft) - DRAFT_KEYS)
        if extra:
            # factoryId, evidence, runId and any action are the plan's, never the draft's.
            raise Refused(f"{where}: unknown fields {extra}; a draft holds {sorted(DRAFT_KEYS)}")
        skeleton = by_finding.get(draft.get("finding"))
        if skeleton is None:
            raise Refused(f"{where}: finding {draft.get('finding')!r} is not one this run answers")
        if draft["finding"] in seen:
            raise Refused(f"{where}: finding {draft['finding']} already has a proposal in this run")
        seen.add(draft["finding"])
        change, body = _change(draft, where)
        key = draft.get("key")
        if key not in skeleton["keys"] or not str(key).endswith(":" + change):
            raise Refused(f"{where}: key must be {' or '.join(skeleton['keys'])} for a {change}"
                          + (" (the open proposal's key: a refresh)" if skeleton["refresh"] else ""))
        signal = draft.get("expectedSignal")
        if not isinstance(signal, str) or len(signal) > 64 or not SIGNAL_RE.match(signal):
            raise Refused(f"{where}: expectedSignal is a health signal's name")
        if isinstance(signals, list) and signals and signal not in signals:
            raise Refused(f"{where}: expectedSignal {signal!r} is not a signal the factory's health read names")
        payload = {"factoryId": planned["factory"], "key": key,
                   "title": _text(draft, "title", TITLE_MAX, where),
                   "problem": _text(draft, "problem", PROBLEM_MAX, where),
                   "expectedSignal": signal, "evidence": skeleton["evidence"], change: body}
        if planned["run_id"]:
            payload["runId"] = planned["run_id"]
        calls.append({"tool": "action_run", "action": RECORD, "factory": planned["factory"],
                      "refresh": skeleton["refresh"], "input": {"name": RECORD, "input": payload}})
    return {"factory": planned["factory"], "calls": calls}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="the run's reads and one proposal skeleton per answered finding")
    p.add_argument("--run", type=Path, required=True)
    r = sub.add_parser("record", help="check the drafts and print the record calls")
    r.add_argument("--run", type=Path, required=True)
    r.add_argument("--drafts", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        run = _load(args.run)
        if not isinstance(run, dict):
            raise Refused(f"{args.run}: a JSON object")
        out = plan(run) if args.cmd == "plan" else record(run, _load(args.drafts))
    except Refused as exc:
        print(f"advisor: refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
