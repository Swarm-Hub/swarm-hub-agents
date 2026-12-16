#!/usr/bin/env python3
"""Tests for factory-troubleshoot (SWC-7785): the fixture pair (a customer's snapshot of one stuck
card and the expected diagnosis) proves the renderer works with no Swarm data; the other cases pin
who each kind of stuck waits on and what the troubleshooter may do about it (FR-11). Stdlib
unittest, also collected by pytest; run with
``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-troubleshoot/tests``."""
from __future__ import annotations

import copy
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / "scripts"))
import diagnose  # noqa: E402

FIXTURES = HERE / "fixtures"
SNAPSHOT = FIXTURES / "snapshot.json"
EXPECTED = FIXTURES / "expected-diagnosis.txt"
# Settings with every optional read named (fleet, register, policy) and the verdict words.
FLEET_SETTINGS = FIXTURES / "settings-fleet.json"

# The skill is portable (FR-2): its text names no seat, person, workspace, card key or memory bank
# of the workspace it was written in. Workspace specifics arrive in the snapshot's settings.
FORBIDDEN = re.compile(
    r"(?i)\b(luke|luca|sam|tom|cole|jude|joe|neo|max|cody|claude-tag|swarm|hindsight|langfuse|SWC-\d+)\b"
)
OWNER_LINE = re.compile(r"^  owner: \S+$", re.MULTILINE)


def load() -> tuple[dict, dict]:
    snapshot = json.loads(SNAPSHOT.read_text())
    return snapshot, diagnose.config_from(snapshot)


def run(snapshot: dict, cfg: dict) -> str:
    return diagnose.render(snapshot, cfg)


class FixtureDiagnosisTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def test_fixture_renders_the_expected_diagnosis(self) -> None:
        self.assertEqual(run(self.snapshot, self.cfg), EXPECTED.read_text())

    def test_cli_matches_and_exits_zero(self) -> None:
        with redirect_stdout(io.StringIO()) as buf:
            code = diagnose.main(["diagnose", "--snapshot", str(SNAPSHOT)])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue(), EXPECTED.read_text())

    def test_a_verdict_on_an_older_head_is_stale(self) -> None:
        text = run(self.snapshot, self.cfg)
        self.assertIn("no verdict at head 3f2a1c0", text)
        self.assertIn("older verdict REWORK at 9e8d7c6 is stale", text)
        self.assertIn("Not read (diagnosis is partial):\n- rails:", text)


class CardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def with_card(self, **changes) -> dict:
        snap = copy.deepcopy(self.snapshot)
        snap["card"].update(changes)
        return snap

    def test_open_question_waits_on_the_owner_and_is_not_answered_for_them(self) -> None:
        text = run(self.with_card(labels=["needs:owner"]), self.cfg)
        self.assertIn("Waits on: the owner — an open needs:owner question", text)
        self.assertIn("Fix (hand off", text)
        self.assertNotIn("Audit:", text)

    def test_architect_question_is_ruled_in_the_bound_format(self) -> None:
        text = run(self.with_card(labels=["needs:architect"]), self.cfg)
        self.assertIn("RULED heading", text)
        self.assertIn("**Decision:** reply", text)
        self.assertIn("Fix (act", text)

    def test_capped_delegate_is_re_homed_to_the_freest_seat(self) -> None:
        snap = self.with_card(state="In Progress", delegate="carol")
        snap["prs"] = []
        snap["seats"].append({"name": "dave", "status": "idle", "quota_5h": 10, "quota_week": 10})
        text = run(snap, self.cfg)
        self.assertIn("Waits on: carol — the seat is capped", text)
        self.assertIn("re-home: change the delegate from carol to dave", text)
        self.assertIn("Audit: one line in a comment on the card", text)

    def test_quiet_delegate_with_no_free_seat_is_re_dispatched(self) -> None:
        snap = self.with_card(state="In Progress", updated_at="2026-10-08T09:00:00Z")
        snap["prs"] = []
        snap["seats"] = [snap["seats"][0]]
        text = run(snap, self.cfg)
        self.assertIn("Waits on: bob — no update for 2 d", text)
        self.assertIn("re-dispatch to bob", text)

    def test_merged_pr_under_an_open_card_moves_it_to_done(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["prs"][0].update(state="merged", merged_at="2026-10-10T12:00:00Z")
        text = run(snap, self.cfg)
        self.assertIn("merged but the card still reads In Review", text)
        self.assertIn("move ACME-42 to Done", text)

    def test_owner_gate_is_handed_off_never_merged(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["prs"][0]["verdicts"].append({"at": "2026-10-10T10:00:00Z", "verdict": "SHIP",
                                           "head_sha": "3f2a1c0d9e", "reviewer": "carol"})
        snap["prs"][0]["labels"] = ["owner-merge"]
        text = run(snap, self.cfg)
        self.assertIn("Waits on: the owner — acme/web#311 is at the owner's gate (label owner-merge)", text)
        self.assertIn("never approve or merge it yourself", text)
        self.assertIn("Fix (hand off", text)

    def test_terminal_bounce_marker_calls_for_the_scan(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["card"]["comments"].append({"at": "2026-10-10T11:00:00Z", "author": "rail",
                                         "body": "<!-- rework-terminal --> third bounce"})
        self.assertIn("Also: the card hit its terminal rework bounce", run(snap, self.cfg))

    def test_no_delegate_is_routed(self) -> None:
        snap = self.with_card(delegate=None, state="Todo", state_type="unstarted")
        snap["prs"] = []
        self.assertIn("route it: set the delegate to bob", run(snap, self.cfg))


class WhyNotRoutedTest(unittest.TestCase):
    """The router's current why-not-routed record: evidence for the card and each open PR, and the
    reason an undelegated card waits."""

    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def undelegated(self) -> dict:
        snap = copy.deepcopy(self.snapshot)
        snap["card"].update(delegate=None, state="Todo", state_type="unstarted")
        snap["prs"] = []
        return snap

    def test_undelegated_card_waits_on_the_router_with_its_reason(self) -> None:
        snap = self.undelegated()
        snap["why_not_routed"] = {"ACME-42": {"reason": "no seat with headroom for class heavy",
                                              "first_seen": "2026-10-10T09:00:00Z",
                                              "last_seen": "2026-10-10T13:40:00Z"}}
        text = run(snap, self.cfg)
        self.assertIn("Waits on: the router — it passes over ACME-42: no seat with headroom for class heavy\n", text)
        self.assertIn("- router: passes over ACME-42 — no seat with headroom for class heavy, "
                      "since 05:00 today, last seen 09:40 today\n", text)
        self.assertIn("route it: set the delegate to bob", text)

    def test_no_entry_prints_no_router_line(self) -> None:
        snap = self.undelegated()
        snap["why_not_routed"] = {"ACME-7": {"reason": "blocked", "first_seen": "2026-10-10T09:00:00Z"}}
        text = run(snap, self.cfg)
        self.assertIn("Waits on: nobody — ACME-42 has no delegate", text)
        self.assertNotIn("router:", text)
        self.assertNotIn("ACME-7", text)

    def test_ready_pr_entry_is_evidence_for_the_card_and_the_pr(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["why_not_routed"] = {"acme/web#311": {"reason": "no reviewer seat free",
                                                   "first_seen": "2026-10-09T10:00:00Z",
                                                   "last_seen": "2026-10-10T13:30:00Z"}}
        card_text = run(snap, self.cfg)
        line = ("- router: passes over acme/web#311 — no reviewer seat free, "
                "since Fri 9 Oct 06:00, last seen 09:30 today\n")
        self.assertIn(line, card_text)
        self.assertIn("Waits on: a reviewer", card_text)
        snap["subject"] = {"kind": "pr", "id": "acme/web#311"}
        self.assertIn(line, run(snap, self.cfg))


class OtherSubjectsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def test_rail_failures_need_a_new_card_and_so_confirmation(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["subject"] = {"kind": "rail", "id": "review-dispatch"}
        snap["rail_events"] = [
            {"at": "2026-10-10T09:00:00Z", "rail": "review-dispatch", "outcome": "error", "message": "no reviewer"},
            {"at": "2026-10-10T12:00:00Z", "rail": "review-dispatch", "outcome": "error", "message": "no reviewer"},
            {"at": "2026-10-10T12:30:00Z", "rail": "review-dispatch", "outcome": "ok"},
        ]
        text = run(snap, self.cfg)
        self.assertIn("ran 3 times in 24 h, 2 failed", text)
        self.assertIn("Fix (confirm — a new card; draft it and file it only after the requester says yes)", text)
        self.assertNotIn("Audit:", text)

    def test_capped_seat_has_its_cards_re_homed(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["subject"] = {"kind": "seat", "id": "carol"}
        snap["seats"][1]["resets_at"] = "2026-10-10T18:00:00Z"
        snap["cards"] = [{"id": "ACME-50", "state": "In Progress", "state_type": "started", "delegate": "carol"}]
        text = run(snap, self.cfg)
        self.assertIn("Waits on: the seat's window until 14:00 today — carol is capped", text)
        self.assertIn("re-home ACME-50 to bob", text)

    def test_pr_subject_draft_waits_on_the_builder(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["subject"] = {"kind": "pr", "id": "acme/web#311"}
        snap["prs"][0]["draft"] = True
        self.assertIn("Waits on: the builder — acme/web#311 is a draft", run(snap, self.cfg))

    def test_unknown_subject_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "snap.json"
            snap = copy.deepcopy(self.snapshot)
            snap["subject"]["kind"] = "deploy"
            bad.write_text(json.dumps(snap))
            with redirect_stderr(io.StringIO()) as err:
                code = diagnose.main(["diagnose", "--snapshot", str(bad)])
        self.assertEqual(code, 2)
        self.assertIn("subject.kind", err.getvalue())


class ProjectPolicyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def test_unbound_register_and_gate_mode_print_nothing_extra(self) -> None:
        text = run(self.snapshot, self.cfg)
        self.assertNotIn("register:", text)
        self.assertNotIn("Gate:", text)

    def test_overlap_naming_the_subject_is_evidence_and_gate_mode_follows_the_fix(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["overlaps"] = [{"a": "ACME-42", "b": "acme/api#9", "note": "both edit billing.py"},
                            {"a": "ACME-7", "b": "ACME-8"}]
        snap["gate_mode"] = "a reviewer merges; the owner clicks only restricted paths"
        text = run(snap, {**self.cfg, "register": "register.overlaps"})
        self.assertIn("- register: ACME-42 overlaps acme/api#9 — both edit billing.py\n", text)
        self.assertNotIn("ACME-7", text)
        self.assertIn("\nGate: a reviewer merges; the owner clicks only restricted paths\n", text)
        self.assertNotIn("overlaps: not in the snapshot", text)

    def test_bound_register_with_no_read_is_named_not_guessed(self) -> None:
        text = run(self.snapshot, {**self.cfg, "register": "register.overlaps"})
        self.assertIn("- overlaps: not in the snapshot; not read", text)


class SettingsTest(unittest.TestCase):
    """The snapshot's ``settings`` overlay the defaults; the skill reads no settings file."""

    def test_settings_with_a_fleet_block(self) -> None:
        cfg = diagnose.config_from({"settings": json.loads(FLEET_SETTINGS.read_text())})
        self.assertEqual(cfg["teams"], ["ACME"])
        self.assertEqual(cfg["projects"], {"web": "acme/web", "api": "acme/api"})
        self.assertEqual(cfg["register"], "register.overlaps")
        self.assertIn("seats", cfg["fleet"])
        self.assertEqual(cfg["decision_header"], "❓ DECISION NEEDED")

    def test_defaults_with_no_settings(self) -> None:
        cfg = diagnose.config_from({"workspace": "Example"})
        self.assertEqual(cfg["name"], "Example")
        self.assertEqual(cfg["owner_label"], "needs:owner")
        self.assertNotIn("fleet", cfg)

    def test_rejects_unknown_and_bad_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown setting"):
            diagnose.config_from({"settings": {"name": "x", "api_key": "nope"}})
        with self.assertRaisesRegex(ValueError, "must be a map"):
            diagnose.config_from({"settings": "name: x"})
        with self.assertRaises(ValueError):
            diagnose.config_from({"settings": {"stuck_hours": "soon"}})

    def test_cli_bad_settings_exit_two_and_no_settings_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "snap.json"
            bad.write_text(json.dumps({**json.loads(SNAPSHOT.read_text()), "settings": {"model": "opus"}}))
            with redirect_stderr(io.StringIO()) as err:
                code = diagnose.main(["diagnose", "--snapshot", str(bad)])
        self.assertEqual(code, 2)
        self.assertIn("unknown setting", err.getvalue())
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            diagnose.main(["diagnose", "--snapshot", str(SNAPSHOT), "--config", "x.yaml"])
        self.assertNotIn("troubleshoot.yaml", (SKILL / "SKILL.md").read_text())


class PortabilityTest(unittest.TestCase):
    def test_skill_text_names_no_seat_person_or_workspace(self) -> None:
        texts = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")), *sorted((SKILL / "assets").glob("*"))]
        self.assertGreaterEqual(len(texts), 3)  # SKILL.md and two references (the examples left with direct mode)
        # metadata.owner is the library's owning unit (README "Ownership"), not text the agent reads.
        hits = [f"{p.relative_to(SKILL)}: {m.group(0)}" for p in texts
                for m in FORBIDDEN.finditer(OWNER_LINE.sub("", p.read_text()))]
        self.assertEqual(hits, [])


class FactoryLineTest(unittest.TestCase):
    """Skill scopes group 15, spec factory-context: the diagnosis opens with the factory line."""

    def test_the_diagnosis_opens_with_the_factory_and_where_it_came_from(self) -> None:
        snapshot, cfg = load()
        snapshot["factory"] = {"name": "web", "workspace": "acme", "source": "repository", "first": True}
        lines = run(snapshot, cfg).splitlines()
        self.assertEqual(lines[0], "Factory: web (workspace acme; from this repository)")
        self.assertEqual(lines[1], 'To change it, say "use factory <name>"; that holds for this session only.')
        self.assertTrue(lines[2].startswith("Diagnosis — "))

    def test_a_switched_factory_reads_from_your_choice_and_a_bad_source_is_refused(self) -> None:
        snapshot, cfg = load()
        snapshot["factory"] = {"name": "api", "workspace": "acme", "source": "choice"}
        self.assertEqual(run(snapshot, cfg).splitlines()[0], "Factory: api (workspace acme; from your choice)")
        snapshot["factory"]["source"] = "remembered"
        with self.assertRaisesRegex(ValueError, "factory source 'remembered'"):
            run(snapshot, cfg)


if __name__ == "__main__":
    unittest.main()
