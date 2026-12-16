#!/usr/bin/env python3
"""Several architects at once: who rules, how a proposal is written and turned into a ruling, and how
an interactive session is logged.

Any number of sessions run the skill. One holds the pass lease (``pass_lease.py``) and runs the
passes; every other one is interactive. The binding ``FACTORY_ARCHITECT_RULERS`` names who may
**rule** (the lead architect and the owner). Any other session **proposes**: it writes the ruling
as a proposal comment on the card, with a fixed marker, and a ruler's session turns it into the
ruling. Unbound, any architect rules, as before. The script builds text and SQL only; the session
makes the calls, so it needs no credential. Stdlib only.

  can-rule --person P [--rulers "a b"]          rule or propose (exit 0 rule, 3 propose); without --rulers
                                                it resolves the binding FACTORY_ARCHITECT_RULERS (the
                                                environment wins, else the workgroup's bindings file);
                                                a binding that cannot be resolved fails closed to propose
  proposal --card C --question Q --person P --session S --text T
                                                the proposal comment body
  row-sql --workspace W --kind K --card C --person P --session S --summary T [--rail-card R]
                                                the ledger row an interactive session writes
  since-sql --workspace W --since ISO           the interactive rows the holder's pass reads

Writing rules that bind the helper:

* an interactive session writes one ledger row per ruling, proposal or hand action, marked
  interactive, naming the person and the session; it never writes the living handover card (the
  holder is that card's only writer), so ``plan_interactive`` drops any write aimed at it;
* a proposal is turned into a ruling only by a ruler (``convert`` fails closed otherwise);
* two open proposals on one question are shown side by side and neither replaces the other.
"""
from __future__ import annotations

import argparse
import os
import re
import sys

import bindings  # the same folder: RULERS resolves like every binding, not from the environment alone

KINDS = ("ruling", "proposal", "hand")
PROPOSAL_MARKER = "architect-proposal:"
RULING_MARKER = "architect-ruling:"
LEDGER_FN = "ops.architect_hand_log_interactive"
SINCE_FN = "ops.architect_hand_log_interactive_since"
SAFE_RE = re.compile(r"^[A-Za-z0-9@#._:/-]{1,128}$")
PERSON_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
HEADER_RE = re.compile(
    r"^architect-proposal: card=(?P<card>\S+) question=(?P<question>\S+) "
    r"by=(?P<by>\S+) session=(?P<session>\S+)\s*$"
)
RULING_RE = re.compile(r"^architect-ruling: proposals=(?P<ids>\S+)\s*$", re.M)
SUMMARY_MAX = 500
EXIT_RULE, EXIT_PROPOSE = 0, 3


class ArchitectError(ValueError):
    pass


def parse_rulers(value: str) -> list[str]:
    """The ``RULERS`` binding: names separated by spaces or commas, compared case-insensitively."""
    return [p.lower() for p in re.split(r"[\s,]+", value or "") if p]


def can_rule(person: str, rulers: list[str]) -> bool:
    """Unbound (empty) keeps today's behaviour: any architect rules. Bound, only a named ruler does."""
    return not rulers or person.strip().lower() in rulers


def _safe(value: str, what: str) -> str:
    if not SAFE_RE.match(value):
        raise ArchitectError(f"{what} {value!r} must match {SAFE_RE.pattern}")
    return value


def _person(value: str) -> str:
    if not PERSON_RE.match(value):
        raise ArchitectError(f"person {value!r} must match {PERSON_RE.pattern}")
    return value


def _literal(text: str, what: str, limit: int = SUMMARY_MAX) -> str:
    """A SQL string literal for free text: quotes doubled, one line, bounded, no control bytes."""
    flat = " ".join(text.split())
    if not flat or len(flat) > limit or "\x00" in text:
        raise ArchitectError(f"{what} must be 1-{limit} characters of text")
    return "'" + flat.replace("'", "''") + "'"


# --- proposals -----------------------------------------------------------------------------------

def proposal_comment(card: str, question: str, person: str, session: str, text: str) -> str:
    """The comment a non-ruler's session writes on the card: the fixed marker line, then the
    ruling as the session would have written it."""
    if not text.strip():
        raise ArchitectError("a proposal needs text")
    header = (f"{PROPOSAL_MARKER} card={_safe(card, 'card')} question={_safe(question, 'question')} "
              f"by={_person(person)} session={_safe(session, 'session')}")
    return f"{header}\n{text.strip()}"


def parse_proposals(comments: list[dict]) -> list[dict]:
    """The proposals among a card's comments (``id``, ``body``, optional ``createdAt``), oldest
    first. A comment whose first line is not the exact marker is not a proposal."""
    out = []
    for c in comments:
        head, _, rest = str(c.get("body", "")).partition("\n")
        m = HEADER_RE.match(head)
        if m:
            out.append({"id": str(c.get("id", "")), "created": c.get("createdAt", ""),
                        "text": rest.strip(), **m.groupdict()})
    return sorted(out, key=lambda p: p["created"])


def ruled_ids(comments: list[dict]) -> set[str]:
    """Proposal ids a ruling comment says it turned into a ruling. A proposal is never a ruling,
    whatever its text quotes, so it cannot take itself (or another proposal) off the open list."""
    ids: set[str] = set()
    for c in comments:
        body = str(c.get("body", ""))
        if HEADER_RE.match(body.partition("\n")[0]):
            continue
        for m in RULING_RE.finditer(body):
            ids.update(i for i in m.group("ids").split(",") if i)
    return ids


def open_proposals(comments: list[dict]) -> list[dict]:
    """Proposals no ruling has taken up: what the lead's next pass lists, so nothing waits silently."""
    done = ruled_ids(comments)
    return [p for p in parse_proposals(comments) if p["id"] not in done]


def by_question(proposals: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for p in proposals:
        groups.setdefault(p["question"], []).append(p)
    return groups


def side_by_side(proposals: list[dict]) -> str:
    """What the ruler reads. A question with one proposal is listed; one with two or more shows every
    proposal under its author and says the ruler must choose, so a later one never hides an earlier."""
    lines: list[str] = []
    for question, group in by_question(proposals).items():
        lines.append(f"{question}: {len(group)} proposal{'s' if len(group) > 1 else ''}"
                     + (" — conflicting, the ruler chooses" if len(group) > 1 else ""))
        for i, p in enumerate(group):
            lines.append(f"  [{chr(65 + i)}] {p['by']} (session {p['session']}, {p['created'] or 'undated'}, "
                         f"id {p['id']}): {' '.join(p['text'].split())}")
    return "\n".join(lines)


def convert(proposals: list[dict], chosen: str, ruler: str, rulers: list[str], letter: str = "A") -> str:
    """The ruling a ruler's session writes from the proposals on one question: the chosen proposal's
    text, the letter first, naming author and ruler, and the line that marks every proposal on the
    question as taken up. Fails closed: a person who may not rule gets an error, never a ruling."""
    if not can_rule(ruler, rulers):
        raise ArchitectError(f"{ruler!r} may not rule: propose instead (rulers: {', '.join(rulers)})")
    questions = {p["question"] for p in proposals}
    if len(questions) != 1:
        raise ArchitectError(f"convert takes the proposals of one question, got {sorted(questions) or 'none'}")
    pick = next((p for p in proposals if p["id"] == chosen), None)
    if pick is None:
        raise ArchitectError(f"chosen proposal {chosen!r} is not among {[p['id'] for p in proposals]}")
    if not re.fullmatch(r"[A-Z]", letter):
        raise ArchitectError("the ruling's letter is one capital letter")
    ids = ",".join(p["id"] for p in proposals)
    body = re.sub(r"^[A-Z] — ", "", pick["text"])  # the proposal's own letter gives way to the ruling's
    return (f"{letter} — {body} (proposed by {pick['by']}, ruled by {_person(ruler)})\n"
            f"{RULING_MARKER} proposals={ids}")


# --- the interactive ledger ----------------------------------------------------------------------

def interactive_row(kind: str, card: str, person: str, session: str, summary: str,
                    rail_card: str = "") -> dict:
    """One row per ruling, proposal or hand action. A hand action names its rail card, as the
    holder's rows do; a ruling or proposal is exempt."""
    if kind not in KINDS:
        raise ArchitectError(f"kind {kind!r} must be one of {', '.join(KINDS)}")
    if kind == "hand" and not rail_card:
        raise ArchitectError("a hand action names its rail card (--rail-card)")
    if not summary.strip() or len(" ".join(summary.split())) > SUMMARY_MAX:
        raise ArchitectError(f"summary must be 1-{SUMMARY_MAX} characters")
    return {"kind": kind, "card": _safe(card, "card"), "person": _person(person),
            "session": _safe(session, "session"), "summary": " ".join(summary.split()),
            "rail_card": _safe(rail_card, "rail card") if rail_card else "", "interactive": True}


def row_sql(workspace: str, row: dict) -> str:
    """The one ledger write an interactive session makes: ``ops.architect_hand_log_interactive``
    (``references/several-architects.md`` is the contract). It marks the row interactive itself."""
    return (
        f"select {LEDGER_FN}('{_safe(workspace, 'workspace')}', '{row['kind']}', '{_safe(row['card'], 'card')}', "
        f"'{_person(row['person'])}', '{_safe(row['session'], 'session')}', {_literal(row['summary'], 'summary')}, "
        f"{_literal(row['rail_card'], 'rail card', 128) if row['rail_card'] else 'null'});"
    )


def since_sql(workspace: str, since: str) -> str:
    """The holder's read: every interactive row after its last pass."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT[\d:.]+(Z|[+-]\d\d:?\d\d)", since):
        raise ArchitectError(f"since {since!r} must be an ISO 8601 time")
    return f"select * from {SINCE_FN}('{_safe(workspace, 'workspace')}', '{since}');"


def plan_interactive(row: dict, workspace: str, handover_card: str, card_comment: str = "") -> list[dict]:
    """Every write an interactive action makes: the ledger row, plus an optional comment on the card
    the action touches. A write aimed at the living handover card is dropped, whoever asks:
    the holder is its only writer."""
    writes = [{"to": "ledger", "sql": row_sql(workspace, row)}]
    if card_comment and row["card"] != handover_card:
        writes.append({"to": row["card"], "comment": card_comment})
    return writes


def summarise_interactive(rows: list[dict]) -> str:
    """The holder's pass: one line per person and kind for the living card's daily summary, from the
    rows it read, then each row's card so the holder can follow up. Empty when there are none."""
    rows = [r for r in rows if r.get("interactive") in (True, "t", "true")]
    if not rows:
        return ""
    counts: dict[tuple[str, str], int] = {}
    for r in rows:
        key = (r["person"], r["kind"])
        counts[key] = counts.get(key, 0) + 1
    parts = [f"{person} {n} {kind}{'s' if n > 1 else ''}" for (person, kind), n in sorted(counts.items())]
    cards = sorted({r["card"] for r in rows})
    return f"Interactive sessions: {', '.join(parts)} ({len(rows)} rows; cards {', '.join(cards)})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("can-rule")
    c.add_argument("--person", required=True)
    c.add_argument("--rulers", default=None)
    p = sub.add_parser("proposal")
    for flag in ("card", "question", "person", "session", "text"):
        p.add_argument(f"--{flag}", required=True)
    r = sub.add_parser("row-sql")
    for flag in ("workspace", "kind", "card", "person", "session", "summary"):
        r.add_argument(f"--{flag}", required=True)
    r.add_argument("--rail-card", default="")
    s = sub.add_parser("since-sql")
    s.add_argument("--workspace", required=True)
    s.add_argument("--since", required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "can-rule":
            # Without the flag the binding decides, resolved the way every binding resolves: the
            # environment wins, else the workgroup's bindings file. Only an unbound (empty) binding
            # lets any architect rule, the documented opt-in default. A resolution that raises fails
            # closed to propose: the safe answer when the gate cannot be resolved.
            if args.rulers is not None:
                rulers = args.rulers
            else:
                try:
                    values, _missing = bindings.resolve(dict(os.environ), bindings.git_toplevel())
                    rulers = values.get("RULERS", "")
                except (ValueError, OSError) as exc:
                    print(f"architects: FACTORY_ARCHITECT_RULERS does not resolve ({exc}); fail closed",
                          file=sys.stderr)
                    print("propose")
                    return EXIT_PROPOSE
            ok = can_rule(args.person, parse_rulers(rulers))
            print("rule" if ok else "propose")
            return EXIT_RULE if ok else EXIT_PROPOSE
        if args.cmd == "proposal":
            print(proposal_comment(args.card, args.question, args.person, args.session, args.text))
        elif args.cmd == "row-sql":
            print(row_sql(args.workspace, interactive_row(
                args.kind, args.card, args.person, args.session, args.summary, args.rail_card)))
        else:
            print(since_sql(args.workspace, args.since))
    except ArchitectError as exc:
        print(f"architects: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
