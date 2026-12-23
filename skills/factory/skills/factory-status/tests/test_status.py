#!/usr/bin/env python3
"""Tests for factory-status (SWC-7265): the fixture pair (a customer's Linear + GitHub snapshot and
the expected report) proves the renderer works with no Swarm data. Stdlib unittest, also collected
by pytest; run with ``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-status/tests``
or ``python3 -m pytest skills/swarm-code/factory/skills/factory-status/tests``."""
from __future__ import annotations

import copy
import io
import itertools
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(SKILL / "scripts"))
import status  # noqa: E402

FIXTURES = HERE / "fixtures"
SNAPSHOT = FIXTURES / "snapshot.json"
EXPECTED = FIXTURES / "expected-report.txt"
# Settings with every optional read named (fleet, register, policy, rules, incidents).
FLEET_SETTINGS = FIXTURES / "settings-fleet.json"


def load() -> tuple[dict, dict]:
    snapshot = json.loads(SNAPSHOT.read_text())
    return snapshot, status.config_from(snapshot)


def fleet_config(snapshot: dict | None = None) -> dict:
    return status.config_from({**(snapshot or {}), "settings": json.loads(FLEET_SETTINGS.read_text())})


class FixtureReportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def test_fixture_renders_the_expected_report(self) -> None:
        self.assertEqual(status.render(self.snapshot, self.cfg), EXPECTED.read_text())

    def test_cli_render_matches_and_exits_zero(self) -> None:
        with redirect_stdout(io.StringIO()) as buf:
            code = status.main(["render", "--snapshot", str(SNAPSHOT)])
        self.assertEqual(code, 0)
        self.assertEqual(buf.getvalue(), EXPECTED.read_text())

    def test_report_is_dated_capped_and_has_every_section(self) -> None:
        text = status.render(self.snapshot, self.cfg)
        self.assertTrue(text.startswith("Factory status — acme — as of Sat 10 Oct 2026 09:45 EDT\n"))
        self.assertLessEqual(status.estimate_tokens(text), 800)
        for heading in ("Incidents open:", "Waiting on the owner (needs:owner):",
                        "Waiting on the architect (needs:architect):", "Stuck (no update for 24 h):",
                        "PRs at the owner's gate:", "Other open PRs:", "Merged in the last 24 h:"):
            self.assertIn(heading, text)
        self.assertNotIn("Fleet", text)  # a customer without the fleet block sees no fleet section
        self.assertNotIn("Not read", text)

    def test_section_rules(self) -> None:
        text = status.render(self.snapshot, self.cfg)
        self.assertIn("cards: Backlog 2 · Todo 1 · In Progress 2 · In Review 2 · Done 1 in 24 h · Canceled 1 in 24 h", text)
        self.assertNotIn("ACME-109", text)  # a cancelled card waits on nobody
        self.assertNotIn("ACME-104", text.split("Stuck")[1])  # backlog is not "stuck"
        self.assertNotIn("ACME-102", text.split("Stuck")[1].split("PRs at")[0])  # touched 2 h ago
        gate = text.split("PRs at the owner's gate:")[1].split("Other open PRs:")[0]
        self.assertIn("acme/web#311", gate)  # review requested from the owner
        self.assertIn("acme/api#87", gate)  # its card carries the owner-gate label
        self.assertNotIn("acme/api#88", gate)  # a draft is never at the gate
        self.assertNotIn("acme/web#290", text)  # merged outside the window


class CostLineTest(unittest.TestCase):
    BASIS = "basis: money spent, API cost plus subscription share, USD"

    def test_cost_prints_total_with_split_basis_and_labelled_list_price(self) -> None:
        snapshot, cfg = load()
        snapshot["cost"] = {"total_usd": 12.344, "metered_usd": 1.2, "subscription_usd": 11.144, "list_price_usd": 40}
        text = status.render(snapshot, cfg)
        self.assertIn(f"- cost today: $12.34 (API $1.20, subscriptions $11.14) · {self.BASIS} · list price $40.00\n", text)

    def test_cost_never_shows_list_price_as_spend_and_skips_missing_figures(self) -> None:
        self.assertEqual(status.cost_line({"total_usd": 3, "list_price_usd": 9}),
                         f"cost today: $3.00 · {self.BASIS} · list price $9.00")
        self.assertEqual(status.cost_line({"list_price_usd": 9}), "")
        self.assertEqual(status.cost_line(None), "")

    # Task 16.2: the price basis is on the cost line, for the period the snapshot names.
    def test_seven_day_cost_names_its_period_and_basis(self) -> None:
        line = status.cost_line({"period": "7d", "total_usd": 6, "metered_usd": 2, "subscription_usd": 4,
                                 "list_price_usd": 17})
        self.assertEqual(line, f"cost 7 d: $6.00 (API $2.00, subscriptions $4.00) · {self.BASIS} · list price $17.00")
        # Money spent comes first; list price is last and always labelled.
        self.assertLess(line.index("$6.00"), line.index("list price"))

    def test_a_subscription_in_another_currency_is_named_in_the_basis_not_converted(self) -> None:
        line = status.cost_line({"period": "7d", "total_usd": 6, "subscription_other_currencies": ["EUR"]})
        self.assertIn(f"{self.BASIS} (EUR subscriptions left out, not converted)", line)

    def test_an_unknown_period_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "cost period '30d'"):
            status.cost_line({"period": "30d", "total_usd": 1})

    def test_no_cost_in_snapshot_means_no_line(self) -> None:
        snapshot, cfg = load()
        self.assertNotIn("cost today", status.render(snapshot, cfg))


class SettingsTest(unittest.TestCase):
    """The snapshot's ``settings`` overlay the defaults; the skill reads no settings file."""

    def test_settings_with_a_fleet_block(self) -> None:
        cfg = fleet_config()
        self.assertEqual(cfg["teams"], ["ACME"])
        self.assertEqual(cfg["projects"], {"web": "acme/web", "api": "acme/api"})
        self.assertEqual(cfg["register"], "register.overlaps")
        self.assertEqual(cfg["timezone"], "America/New_York")
        self.assertIn("seats", cfg["fleet"])
        self.assertIn("Awaiting Merge", cfg["active_states"])

    def test_defaults_fill_minimal_settings(self) -> None:
        cfg = status.config_from({"settings": {"name": "solo"}})
        self.assertEqual(cfg["name"], "solo")
        self.assertEqual(cfg["token_cap"], "800")
        self.assertEqual(cfg["owner_label"], "needs:owner")
        self.assertNotIn("fleet", cfg)
        self.assertEqual(status.config_from({"workspace": "Example"})["name"], "Example")

    def test_rejects_unknown_and_bad_values(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown setting"):
            status.config_from({"settings": {"name": "x", "api_key": "nope"}})
        with self.assertRaisesRegex(ValueError, "must be a map"):
            status.config_from({"settings": ["name"]})
        with self.assertRaisesRegex(ValueError, "unknown timezone"):
            status.config_from({"settings": {"timezone": "Mars/Olympus"}})
        with self.assertRaisesRegex(ValueError, "'fleet' must be a map"):
            status.config_from({"settings": {"fleet": "a"}})
        self.assertEqual(status.config_from({"settings": {"teams": "ACME"}})["teams"], ["ACME"])

    def test_cli_bad_settings_exit_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "snap.json"
            bad.write_text(json.dumps({**json.loads(SNAPSHOT.read_text()), "settings": {"model": "opus"}}))
            with redirect_stderr(io.StringIO()) as err:
                code = status.main(["render", "--snapshot", str(bad)])
        self.assertEqual(code, 2)
        self.assertIn("unknown setting", err.getvalue())

    def test_cli_has_no_settings_file(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            status.main(["render", "--snapshot", str(SNAPSHOT), "--config", "x.yaml"])


class FleetAndGapsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, _ = load()
        self.cfg = fleet_config(self.snapshot)

    def test_fleet_section_lists_seats_needing_attention_and_recent_rail_errors(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["fleet"] = {
            "seats": [{"name": "tom", "status": "available", "quota_5h": 20, "quota_week": 40},
                      {"name": "cole", "status": "capped", "quota_5h": 100, "quota_week": 71},
                      {"name": "jude", "status": "available", "quota_5h": 93, "quota_week": 50}],
            "rail_errors": [{"at": "2026-10-10T13:00:00Z", "rail": "review-dispatch", "message": "no seat"},
                            {"at": "2026-10-01T13:00:00Z", "rail": "old", "message": "aged out"}],
        }
        text = status.render(snap, self.cfg)
        fleet = text.split("Fleet:")[1]
        self.assertIn("seats: available 2 · capped 1", fleet)
        self.assertIn("cole capped (5h 100%, week 71%)", fleet)
        self.assertIn("jude available (5h 93%, week 50%)", fleet)
        self.assertNotIn("tom available", fleet)
        self.assertIn("09:00 rail review-dispatch: no seat", fleet)
        self.assertNotIn("aged out", fleet)

    def test_unread_sources_are_named_never_guessed(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["prs"]
        snap["unread"] = [{"source": "fleet", "reason": "factory_status read timed out"}]
        text = status.render(snap, self.cfg)
        unread = text.split("Not read (answer is partial):")[1].split("Incidents")[0]
        self.assertIn("fleet: factory_status read timed out", unread)
        self.assertIn("prs: not in the snapshot; not read", unread)
        self.assertNotIn("PRs at the owner's gate", text)

    def test_cap_trims_low_priority_sections_first(self) -> None:
        big = copy.deepcopy(self.snapshot)
        for n in range(200):
            big["cards"].append({"id": f"ACME-9{n:03d}", "title": "a long-stuck card with a fairly long title here",
                                 "state": "In Progress", "state_type": "started", "delegate": "bob",
                                 "labels": [], "updated_at": "2026-10-01T09:00:00Z"})
            big["prs"].append({"repo": "acme/web", "number": 1000 + n, "title": "an open pull request",
                               "state": "open", "draft": True, "labels": [], "updated_at": "2026-10-09T09:00:00Z"})
        text = status.render(big, self.cfg)
        self.assertLessEqual(status.estimate_tokens(text), 800)
        self.assertIn("more (ask for the full list)", text)
        self.assertIn("ACME-120 Checkout 5xx spike", text)  # higher-priority sections survive
        self.assertIn("ACME-104", text)

    def test_state_names_decide_when_no_state_type(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        for c in snap["cards"]:
            c.pop("state_type")
        text = status.render(snap, self.cfg)
        self.assertIn("ACME-103 Migrate invoices", text.split("Stuck")[1])
        self.assertNotIn("ACME-109", text)


class McpModeTest(unittest.TestCase):
    """MCP mode (control-surface slice 22): each figure names the read behind it, and a failed read is
    named under Not read with its error, never filled in."""

    VIA = {"cards": "list kind work", "prs": "list kind prs", "fleet": "list kind quota", "incidents": "list kind work"}

    def setUp(self) -> None:
        self.snapshot, self.cfg = load()
        self.snapshot["read_via"] = dict(self.VIA)

    def test_every_source_read_names_its_read_once_on_the_board(self) -> None:
        text = status.render(self.snapshot, self.cfg)
        line = next(ln for ln in text.splitlines() if ln.startswith("- read via: "))
        self.assertEqual(line, "- read via: cards ← list kind work · incidents ← list kind work · prs ← list kind prs")
        self.assertNotIn("fleet ←", line)  # not in the snapshot, so not claimed as read

    def test_a_failed_read_is_not_read_with_its_error_and_never_claimed(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["prs"]
        snap["unread"] = [{"source": "prs", "reason": "list kind prs failed: dependency_unavailable (retryable)"}]
        text = status.render(snap, self.cfg)
        unread = text.split("Not read (answer is partial):")[1].split("Incidents")[0]
        self.assertIn("prs: list kind prs failed: dependency_unavailable (retryable)", unread)
        self.assertNotIn("prs ←", text)
        self.assertNotIn("PRs at the owner's gate", text)
        self.assertIn("cards ← list kind work", text)

    def test_read_via_is_never_trimmed(self) -> None:
        big = copy.deepcopy(self.snapshot)
        for n in range(200):
            big["prs"].append({"repo": "acme/web", "number": 2000 + n, "title": "an open pull request",
                               "state": "open", "draft": True, "labels": [], "updated_at": "2026-10-09T09:00:00Z"})
        text = status.render(big, self.cfg)
        self.assertIn("more (ask for the full list)", text)
        self.assertIn("- read via: cards ← list kind work", text)

    def test_without_read_via_the_report_is_unchanged(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["read_via"]
        self.assertEqual(status.render(snap, self.cfg), EXPECTED.read_text())


class McpNoBindingFileTest(unittest.TestCase):
    """With no settings in the snapshot the report renders with the built-in defaults."""

    def snap(self) -> dict:
        snapshot, _ = load()
        for key in ("fleet", "incidents", "gate_mode", "overlaps", "settings"):
            snapshot.pop(key, None)
        snapshot["workspace"] = "Example Group"
        snapshot["read_via"] = {"cards": "list kind work", "prs": "list kind prs"}
        snapshot["unread"] = [{"source": "holders", "reason": "who holds a card is not read: list kind stuck_cards gives none"}]
        return snapshot

    def test_cli_renders_without_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "snap.json"
            path.write_text(json.dumps(self.snap()))
            with redirect_stdout(io.StringIO()) as buf:
                code = status.main(["render", "--snapshot", str(path)])
        self.assertEqual(code, 0)
        text = buf.getvalue()
        self.assertTrue(text.startswith("Factory status — Example Group — as of "))
        self.assertIn("read via: cards ← list kind work", text)
        self.assertIn("holders: who holds a card is not read", text)
        self.assertNotIn("Fleet", text)

    def test_unread_holders_are_never_written_as_nobody(self) -> None:
        snap = self.snap()
        for c in snap["cards"]:
            c.pop("delegate", None)
        text = status.render(snap, status.config_from(snap))
        self.assertIn("Stuck", text)
        self.assertIn("holder not read", text)
        self.assertNotIn("held by nobody", text)
        self.assertNotIn("no delegate", text)

    def test_header_falls_back_to_workspace(self) -> None:
        snap = self.snap()
        del snap["workspace"]
        self.assertTrue(status.render(snap, status.config_from(snap)).startswith("Factory status — workspace — as of "))

    def test_skill_text_names_no_settings_file(self) -> None:
        text = (SKILL / "SKILL.md").read_text()
        self.assertNotIn("--config", text)
        self.assertNotIn("status.yaml", text)
        self.assertIn("Pass `state` with every `labels` filter", text)


class ProjectPolicyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot, self.cfg = load()

    def test_no_register_and_no_gate_mode_print_nothing_extra(self) -> None:
        text = status.render(self.snapshot, self.cfg)
        self.assertNotIn("Overlapping work", text)
        self.assertNotIn("- gate:", text)

    def test_bound_register_adds_the_overlap_section_and_names_it_when_unread(self) -> None:
        cfg = {**self.cfg, "register": "register.overlaps"}
        text = status.render(self.snapshot, cfg)
        self.assertIn("overlaps: not in the snapshot; not read", text)
        snap = copy.deepcopy(self.snapshot)
        snap["overlaps"] = [{"a": "ACME-101", "b": "acme/web#311", "note": "both edit checkout.py"}]
        text = status.render(snap, cfg)
        self.assertIn("Overlapping work:\n- ACME-101 and acme/web#311 — both edit checkout.py", text)
        self.assertNotIn("Not read", text)

    def test_gate_mode_is_one_board_line_in_the_settings_words(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["gate_mode"] = "a reviewer merges; the owner clicks only restricted paths"
        text = status.render(snap, self.cfg)
        self.assertIn("- gate: a reviewer merges; the owner clicks only restricted paths\n", text)


class RuleSpeedTest(unittest.TestCase):
    def setUp(self) -> None:
        snapshot, cfg = load()
        self.snapshot = copy.deepcopy(snapshot)
        self.cfg = {**cfg, "rules": "rules latency view + parked items"}

    def test_unbound_rules_print_nothing(self) -> None:
        text = status.render(self.snapshot, {**self.cfg, "rules": ""})
        self.assertNotIn("Rule speed", text)
        self.assertNotIn("Parked", text)

    def test_events_mode_rules_list_mode_times_target_and_verdict(self) -> None:
        self.snapshot["rule_speed"] = {
            "rules": [
                {"rule": "review-dispatch", "mode": "events", "actions": 40, "median_s": 12, "p95_s": 48, "target_s": 60},
                {"rule": "auto-rebase", "mode": "events", "actions": 9, "median_s": 90, "p95_s": 400, "target_s": 300},
                {"rule": "route-todo", "mode": "events", "actions": 0, "median_s": None, "p95_s": None, "target_s": 60},
                {"rule": "auto-promote", "mode": "shadow", "target_s": 60},
                {"rule": "decision-relay", "mode": "pass", "target_s": 60},
            ],
            "background_share_pct": 3.5,
        }
        self.snapshot["parked"] = []
        text = status.render(self.snapshot, self.cfg)
        speed = text.split("Rule speed (7 d):")[1].split("Parked by")[0]
        self.assertIn("review-dispatch events — median 12 s, 95th 48 s, target 60 s — inside", speed)
        self.assertIn("auto-rebase events — median 90 s, 95th 400 s, target 300 s — over", speed)
        self.assertIn("route-todo events — no actions in 7 d; target 60 s", speed)
        self.assertNotIn("median 0 s", speed)  # no action is never shown as zero seconds
        self.assertIn("auto-promote shadow — decides and records, does not act; no times", speed)
        self.assertNotIn("decision-relay", speed)
        self.assertIn("found only by the background check: 3.5% (events are being missed)", speed)

    def test_parked_item_lists_rule_and_reason(self) -> None:
        self.snapshot["rule_speed"] = {"rules": []}
        self.snapshot["parked"] = [{"item": "acme/web#12", "rule": "auto-promote",
                                    "reason": "forge timeout", "parked_at": "2026-10-10T05:00:00Z"}]
        text = status.render(self.snapshot, self.cfg)
        self.assertIn("Parked by the rules runner:\n- acme/web#12 — auto-promote failed: forge timeout, parked 01:00", text)

    def test_every_rule_in_pass_says_serial_pass_and_gives_no_times(self) -> None:
        self.snapshot["rule_speed"] = {"rules": [{"rule": "auto-promote", "mode": "pass", "target_s": 60}],
                                       "background_share_pct": 0}
        self.snapshot["parked"] = []
        text = status.render(self.snapshot, self.cfg)
        self.assertIn("Rule speed (7 d):\n- every rule runs in the serial pass; no times", text)
        self.assertIn("Parked by the rules runner: none", text)
        self.assertNotIn("median", text)
        self.assertNotIn("background check", text)

    def test_unread_when_bound_but_missing(self) -> None:
        text = status.render(self.snapshot, self.cfg)
        self.assertIn("rule_speed: not in the snapshot; not read", text)
        self.assertIn("parked: not in the snapshot; not read", text)
        # A failed read is never reported as a fact: no "serial pass", no "Parked … none".
        self.assertNotIn("serial pass", text)
        self.assertNotIn("Rule speed", text)
        self.assertNotIn("Parked by the rules runner", text)

    def test_named_unread_hides_the_section_even_when_present(self) -> None:
        self.snapshot["rule_speed"] = {}
        self.snapshot["parked"] = []
        self.snapshot["unread"] = [{"source": "rule_speed", "reason": "latency read timed out"},
                                   {"source": "parked", "reason": "parked read timed out"}]
        text = status.render(self.snapshot, self.cfg)
        self.assertIn("rule_speed: latency read timed out", text)
        self.assertIn("parked: parked read timed out", text)
        self.assertNotIn("serial pass", text)
        self.assertNotIn("Parked by the rules runner", text)

    def test_fleet_settings_name_rules(self) -> None:
        self.assertTrue(fleet_config()["rules"])


class PortabilityTest(unittest.TestCase):
    FORBIDDEN = re.compile(
        r"(?i)\b(luke|luca|sam|tom|cole|jude|joe|neo|max|cody|claude-tag|swarm|hindsight|langfuse|SWC-\d+)\b"
    )
    OWNER_LINE = re.compile(r"^  (owner|source): .*$", re.MULTILINE)

    def test_skill_text_and_examples_name_no_workspace(self) -> None:
        texts = [SKILL / "SKILL.md", SKILL / "README.md", *sorted((SKILL / "references").glob("*.md"))]
        hits = [f"{p.relative_to(SKILL)}: {m.group(0)}" for p in texts
                for m in self.FORBIDDEN.finditer(self.OWNER_LINE.sub("", p.read_text(encoding="utf-8")))]
        self.assertEqual(hits, [])


class TimeTest(unittest.TestCase):
    def test_stamps_follow_the_bound_timezone_across_the_october_change(self) -> None:
        tz = status.zone({"timezone": "Europe/London"})
        self.assertEqual(status.stamp(datetime(2026, 10, 25, 0, 30, tzinfo=timezone.utc), tz), "Sun 25 Oct 01:30")
        self.assertEqual(status.stamp(datetime(2026, 10, 25, 1, 30, tzinfo=timezone.utc), tz), "Sun 25 Oct 01:30")
        self.assertEqual(status.as_of(datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc), tz), "Mon 5 Jan 2026 09:00 GMT")
        now = datetime(2026, 10, 10, 13, 0, tzinfo=timezone.utc)
        self.assertEqual(status.stamp(datetime(2026, 10, 10, 8, 0, tzinfo=timezone.utc), tz, now), "09:00")

    def test_utc_needs_no_tzdata(self) -> None:
        self.assertIs(status.zone({"timezone": "UTC"}), timezone.utc)


class FactoryContextTest(unittest.TestCase):
    """Skill scopes group 15, spec factory-context: the answer's first line names the factory, the
    workspace and where the factory came from; all factories give one section each, never a sum."""

    def with_factory(self, source: str, first: bool = False, name: str = "web") -> str:
        snapshot, cfg = load()
        snapshot["factory"] = {"name": name, "workspace": "acme", "source": source, "first": first}
        return status.render(snapshot, cfg)

    # Scenario: In a repository
    def test_in_a_repository_the_first_line_says_so_and_how_to_change_it(self) -> None:
        lines = self.with_factory("repository", first=True).splitlines()
        self.assertEqual(lines[0], "Factory: web (workspace acme; from this repository)")
        self.assertEqual(lines[1], 'To change it, say "use factory <name>"; that holds for this session only.')
        self.assertTrue(lines[2].startswith("Factory status — acme — as of "))

    def test_only_the_first_answer_says_how_to_change_it(self) -> None:
        self.assertNotIn("To change it", self.with_factory("repository", first=False))

    # Scenario: Switch
    def test_after_a_switch_the_first_line_names_the_chosen_factory_from_your_choice(self) -> None:
        self.assertEqual(self.with_factory("choice", name="api").splitlines()[0],
                         "Factory: api (workspace acme; from your choice)")

    # Scenario: A new session
    def test_a_new_session_starts_from_the_repository_again(self) -> None:
        self.with_factory("choice", name="api")
        # The renderer keeps nothing between answers: a new session's snapshot is all it reads.
        self.assertEqual(self.with_factory("repository", first=True).splitlines()[0],
                         "Factory: web (workspace acme; from this repository)")

    def test_every_source_has_its_words_and_an_unknown_one_is_refused(self) -> None:
        self.assertEqual(self.with_factory("request").splitlines()[0], "Factory: web (workspace acme; from your request)")
        self.assertEqual(self.with_factory("only").splitlines()[0], "Factory: web (workspace acme; from your only factory)")
        with self.assertRaisesRegex(ValueError, "factory source 'memory'"):
            self.with_factory("memory")

    def test_the_factory_line_is_never_trimmed(self) -> None:
        snapshot, _ = load()
        snapshot["factory"] = {"name": "web", "workspace": "acme", "source": "repository"}
        cfg = status.config_from({**snapshot, "settings": {**snapshot.get("settings", {}), "token_cap": "400"}})
        self.assertTrue(status.render(snapshot, cfg).startswith("Factory: web (workspace acme; from this repository)\n"))

    def all_factories(self) -> dict:
        web, _ = load()
        api = copy.deepcopy(web)
        web.update(factory={"name": "web", "workspace": "acme", "source": "request"},
                   cost={"total_usd": 1.25, "metered_usd": 1.25})
        api.update(factory={"name": "api", "workspace": "acme", "source": "request"},
                   cost={"total_usd": 2.5, "metered_usd": 2.5})
        api["cards"] = api["cards"][:2]
        settings = web.pop("settings", {})
        api.pop("settings", None)
        return {"generated_at": web["generated_at"], "workspace": "acme", "settings": settings, "first": True,
                "factories": [web, api]}

    # Scenario: All factories
    def test_all_factories_give_one_section_each_with_its_own_counts_and_cost(self) -> None:
        text = status.render(self.all_factories(), status.config_from(self.all_factories()))
        lines = text.splitlines()
        self.assertEqual(lines[0], "Factory: all yours, 2 (workspace acme; from your request)")
        self.assertIn("To change it", lines[1])
        self.assertEqual([l for l in lines if l.startswith("== ")], ["== web ==", "== api =="])
        web, api = text.split("== web ==")[1].split("== api ==")
        self.assertIn("Factory status — web — as of", web)
        self.assertIn("Factory status — api — as of", api)
        self.assertIn("cost today: $1.25 (API $1.25)", web)
        self.assertIn("cost today: $2.50 (API $2.50)", api)
        self.assertEqual(sum(1 for l in lines if l.startswith("- cards: ")), 2)

    def test_no_figure_in_the_all_factories_answer_is_a_sum(self) -> None:
        text = status.render(self.all_factories(), status.config_from(self.all_factories()))
        self.assertNotIn("$3.75", text)  # 1.25 + 2.50
        web_cards = re.search(r"== web ==.*?- cards: ([^\n]*)", text, re.S).group(1)
        api_cards = re.search(r"== api ==.*?- cards: ([^\n]*)", text, re.S).group(1)
        self.assertNotEqual(web_cards, api_cards)
        for line in text.splitlines():
            self.assertNotRegex(line.lower(), r"\b(total|sum|combined|all factories)\b")

    def test_factories_beside_top_level_sources_are_refused(self) -> None:
        mixed = self.all_factories()
        mixed["cards"] = []
        with self.assertRaisesRegex(ValueError, "never merged"):
            status.render(mixed, status.config_from(mixed))

    def test_cli_renders_all_factories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "all.json"
            path.write_text(json.dumps(self.all_factories()))
            with redirect_stdout(io.StringIO()) as buf:
                code = status.main(["render", "--snapshot", str(path)])
        self.assertEqual(code, 0)
        self.assertTrue(buf.getvalue().startswith("Factory: all yours, 2 (workspace acme; from your request)\n"))


FACTORY_SNAPSHOT = FIXTURES / "factory-snapshot.json"
FACTORY_REPORT = FIXTURES / "factory-report.txt"


def load_factory() -> tuple[dict, dict]:
    snapshot = json.loads(FACTORY_SNAPSHOT.read_text())
    return snapshot, status.config_from(snapshot)


def section(text: str, title: str) -> str:
    """The lines of one section, up to the next line that is not a list item."""
    lines = text.split(f"\n{title}:\n", 1)[1].splitlines()
    return "\n".join(itertools.takewhile(lambda ln: ln.startswith("- "), lines))


class MemberAsksForStatusTest(unittest.TestCase):
    """Skill scopes group 16, spec factory-context "The status skill reports one factory's health, cost and
    open questions", scenario "A member asks for status": one open incident, seven-day spend and three open
    questions, two of which the caller may answer."""

    def setUp(self) -> None:
        self.snapshot, self.cfg = load_factory()
        self.text = status.render(self.snapshot, self.cfg)

    def test_fixture_renders_the_expected_report(self) -> None:
        self.assertEqual(self.text, FACTORY_REPORT.read_text())
        with redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(status.main(["render", "--snapshot", str(FACTORY_SNAPSHOT)]), 0)
        self.assertEqual(buf.getvalue(), FACTORY_REPORT.read_text())

    def test_the_report_names_the_incident(self) -> None:
        self.assertEqual(section(self.text, "Incidents open"), "- review-wait — open since 12:40, not acknowledged")
        self.assertIn("- flow health: attention (Review waiting) · reading 13:40, 5 min old · 1 not applicable\n",
                      self.text)

    def test_the_report_gives_the_seven_day_spend_with_its_basis(self) -> None:
        self.assertIn("- cost 7 d: $41.50 (API $6.25, subscriptions $35.25) · basis: money spent, API cost plus "
                      "subscription share, USD · list price $212.80\n", self.text)

    def test_the_two_questions_come_before_the_count_of_three(self) -> None:
        lines = section(self.text, "Open questions you may answer").splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("- ACME-104 Q1: Which error-tracking vendor"))  # oldest first
        self.assertTrue(lines[1].startswith("- ACME-105 Q2: Split now"))
        self.assertIn("due Sun 11 Oct 09:15", lines[1])
        self.assertEqual(lines[2], "- open questions: 3 in all, 2 you may answer")

    def test_the_count_survives_the_cap(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["questions"]["may_answer"] *= 40
        snap["questions"]["open"] = 90
        text = status.render(snap, status.config_from(snap))
        self.assertLessEqual(status.estimate_tokens(text), 800)
        self.assertIn("more (ask for the full list)", text)
        self.assertIn("- open questions: 90 in all, 80 you may answer\n", text)

    def test_no_question_to_answer_still_gives_the_count(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["questions"] = {"open": 3, "may_answer": []}
        text = status.render(snap, status.config_from(snap))
        self.assertIn("Open questions you may answer: none\n- open questions: 3 in all, 0 you may answer\n", text)

    def test_malformed_questions_are_refused(self) -> None:
        for bad in ({"may_answer": []}, {"open": 1, "may_answer": [{}, {}]}, {"open": True}, []):
            snap = copy.deepcopy(self.snapshot)
            snap["questions"] = bad
            with self.assertRaises(ValueError):
                status.render(snap, status.config_from(snap))


class ReadingIsMissingTest(unittest.TestCase):
    """Scenario "A reading is missing": a factory whose flow health cannot be read is reported as not read,
    never as healthy. Task 16.2: the same for an unreadable incidents or questions read."""

    def setUp(self) -> None:
        self.snapshot, self.cfg = load_factory()

    def render_without(self, source: str, reason: str | None = None) -> str:
        snap = copy.deepcopy(self.snapshot)
        del snap[source]
        if reason:
            snap["unread"].append({"source": source, "reason": reason})
        return status.render(snap, status.config_from(snap))

    def not_read(self, text: str) -> str:
        return section(text, "Not read (answer is partial)")

    def test_flow_health_that_failed_is_not_read_and_never_healthy(self) -> None:
        text = self.render_without("flow_health", "list kind flow_health failed: dependency_unavailable")
        self.assertIn("- flow_health: list kind flow_health failed: dependency_unavailable", self.not_read(text))
        self.assertNotIn("flow health:", text)
        self.assertNotIn("healthy", text)
        self.assertNotIn("flow_health ←", text)

    def test_flow_health_left_out_is_named_even_without_a_reason(self) -> None:
        text = self.render_without("flow_health")
        self.assertIn("- flow_health: not in the snapshot; not read", self.not_read(text))
        self.assertNotIn("healthy", text)

    def test_a_named_unread_reading_is_never_rendered_even_when_present(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["flow_health"]["signals"] = {"merge-wait": {"state": "ok"}}
        snap["unread"].append({"source": "flow_health", "reason": "no reading for this factory"})
        text = status.render(snap, status.config_from(snap))
        self.assertNotIn("healthy", text)

    def test_unread_incidents_and_questions_are_not_read_never_none(self) -> None:
        text = self.render_without("incidents", "list kind incidents failed: timeout")
        self.assertIn("- incidents: list kind incidents failed: timeout", self.not_read(text))
        self.assertNotIn("Incidents open", text)
        text = self.render_without("questions", "list kind questions failed: not authorized")
        self.assertIn("- questions: list kind questions failed: not authorized", self.not_read(text))
        self.assertNotIn("Open questions", text)
        self.assertNotIn("open questions:", text)

    def test_unread_cost_is_not_read(self) -> None:
        text = self.render_without("cost", "workspace_overview gave no spend: usage:read not granted")
        self.assertIn("- cost: workspace_overview gave no spend", self.not_read(text))
        self.assertNotIn("cost 7 d", text)

    def test_a_workspace_snapshot_without_a_factory_is_unchanged(self) -> None:
        snapshot, cfg = load()
        self.assertEqual(status.render(snapshot, cfg), EXPECTED.read_text())


class WaitsProgrammesRulingsTest(unittest.TestCase):
    """Factory-without-architect group 8, spec "The status report names what waits and on whom", scenario "A member
    asks how a factory is doing": two open items at two levels, one programme with a held group, three rulings."""

    def setUp(self) -> None:
        self.snapshot, self.cfg = load_factory()
        self.text = status.render(self.snapshot, self.cfg)

    def test_the_two_items_name_the_level_each_waits_on_oldest_first(self) -> None:
        self.assertEqual(section(self.text, "Waiting, by level"),
                         "- task ACME-106 Rotate the deploy key — waits on admin, open 24 h, overdue\n"
                         "- question ACME-105 Q2: Split now, or after the billing work lands? — waits on member, open 4 h")

    def test_the_programme_gives_its_groups_states_and_its_held_group(self) -> None:
        self.assertEqual(section(self.text, "Programmes"),
                         "- ACME-100 Checkout rebuild — approved; groups: planned 1 · held 1 · filed 1 · merged 1\n"
                         "- held: §4 waits for the billing work")

    def test_the_three_rulings_come_newest_first_with_their_reasons(self) -> None:
        lines = section(self.text, "Newest rulings").splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0], "- 11:00 Close-outs before new programmes — three programmes stalled at their "
                                   "last card (dana)")
        self.assertIn("ACME-103 Q1 Keep logs for 30 or 90 days? answered A (30 days) — the customer asked", lines[1])
        self.assertTrue(lines[2].endswith("(alice), replaced"))

    def test_only_the_newest_five_rulings(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["rulings"] = [dict(snap["rulings"][0], text=f"R{i}", at=f"2026-10-0{i}T10:00:00Z") for i in range(1, 8)]
        lines = section(status.render(snap, status.config_from(snap)), "Newest rulings").splitlines()
        self.assertEqual([ln.split()[5] for ln in lines], ["R7", "R6", "R5", "R4", "R3"])

    def test_a_decision_taken_by_default_says_so(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["rulings"] = [dict(snap["rulings"][1], by=None, by_default=True, reason="")]
        text = status.render(snap, status.config_from(snap))
        self.assertIn("— no reason given (by default)", section(text, "Newest rulings"))

    def test_none_read_prints_none(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap.update(waiting=[], programmes=[], rulings=[])
        text = status.render(snap, status.config_from(snap))
        for title in ("Waiting, by level", "Programmes", "Newest rulings"):
            self.assertIn(f"\n{title}: none\n", text)

    def test_malformed_rows_are_refused(self) -> None:
        for source, bad in (("waiting", {}), ("programmes", [1]), ("rulings", "x"),
                            ("programmes", [{"groups": {}}])):
            snap = copy.deepcopy(self.snapshot)
            snap[source] = bad
            with self.assertRaises(ValueError):
                status.render(snap, status.config_from(snap))

    def test_a_snapshot_missing_waiting_names_it_under_not_read(self) -> None:
        for source in ("waiting", "programmes", "rulings"):
            snap = copy.deepcopy(self.snapshot)
            del snap[source]
            text = status.render(snap, status.config_from(snap))
            self.assertIn(f"- {source}: not in the snapshot; not read",
                          section(text, "Not read (answer is partial)"))
            self.assertNotIn(f"{source} ←", text)
        snap = copy.deepcopy(self.snapshot)
        snap["unread"].append({"source": "waiting", "reason": "list kind factory_waiting failed: not found"})
        text = status.render(snap, status.config_from(snap))
        self.assertNotIn("Waiting, by level", text)
        self.assertIn("- waiting: list kind factory_waiting failed: not found", text)


class NoTrackerTest(unittest.TestCase):
    """Scenario "A workspace with no tracker": the platform alone holds the cards; the report still lists the open
    decisions, the rulings and the programmes, which read the platform, not the tracker."""

    def test_no_cards_and_no_prs_still_give_the_three_sections(self) -> None:
        snap, _ = load_factory()
        for source in ("cards", "prs"):
            del snap[source]
            del snap["read_via"][source]
        text = status.render(snap, status.config_from(snap))
        self.assertIn("Open questions you may answer:\n- ACME-104 Q1", text)
        self.assertIn("Waiting, by level:\n- task ACME-106", text)
        self.assertIn("Programmes:\n- ACME-100 Checkout rebuild", text)
        self.assertIn("Newest rulings:\n- 11:00 Close-outs before new programmes", text)
        self.assertNotIn("Waiting on the owner", text)


CHECKIN_SNAPSHOT = FIXTURES / "checkin-snapshot.json"
QUESTION_ID = "c4d8e2a6-1f3b-4a5c-9e7d-2b6f0a8c4e19"
STEP_ID = "7a2e9c41-5b3d-4e8f-a1c6-0d9b2f4e8a13"


class CheckInTest(unittest.TestCase):
    """Spec "The check-in lists what waits on the person and takes each answer" (ruling Q3 A: rendered by
    ``status.py checkin``)."""

    def setUp(self) -> None:
        self.snapshot = json.loads(CHECKIN_SNAPSHOT.read_text())

    def render(self, snap: dict | None = None) -> str:
        snap = snap if snap is not None else self.snapshot
        return status.render_checkin(snap, status.config_from(snap))

    def item(self, text: str, n: int) -> list[str]:
        lines = text.splitlines()
        start = next(i for i, ln in enumerate(lines) if ln.startswith(f"{n}. "))
        return list(itertools.takewhile(lambda ln: ln.startswith("   "), lines[start + 1:]))

    def test_cli_renders_the_check_in(self) -> None:
        with redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(status.main(["checkin", "--snapshot", str(CHECKIN_SNAPSHOT)]), 0)
        text = buf.getvalue()
        self.assertTrue(text.startswith("Factory: web (workspace acme; from this repository)\n1. question "))
        self.assertTrue(text.endswith("(list kind waiting, list kind questions, 13:45)\n"))

    def test_a_question_shows_the_raisers_recommendation_first(self) -> None:
        text = self.render()
        self.assertIn("1. question ACME-105 Q2: Split now, or after the billing work lands? — member level, open 2 d, "
                      "due Sun 11 Oct 09:15\n", text)
        self.assertEqual(self.item(text, 1), ["   B) After the billing work (recommended)", "   A) Split now",
                                              "   C) Never", "   answer: a letter, and a reason if you like"])

    def test_with_no_option_marked_the_default_letter_is_the_recommendation(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["questions"][0]["options"][1]["text"] = "After the billing work"
        self.assertEqual(self.item(self.render(snap), 1)[0], "   A) Split now (recommended)")
        snap["questions"][0]["default_letter"] = None
        self.assertEqual(self.item(self.render(snap), 1)[:3], ["   A) Split now", "   B) After the billing work",
                                                               "   C) Never"])

    def as_task(self) -> dict:
        """The same snapshot from a platform that has renamed the kind and the action (group 9)."""
        snap = copy.deepcopy(self.snapshot)
        row = next(r for r in snap["waiting"] if r["kind"] == "step")
        row["kind"] = "task"
        row["answer"] = {"how": "action", "action": "approval.task.answer", "input": {"taskId": STEP_ID}}
        return snap

    def test_a_task_takes_done_or_cannot_with_a_note_under_either_kind_name(self) -> None:
        for snap, action in ((self.snapshot, "approval.step.answer"), (self.as_task(), "approval.task.answer")):
            text = self.render(snap)
            self.assertIn("2. task ACME-106 Rotate the deploy key — lead level, open 24 h, due 09:00, overdue\n", text)
            self.assertEqual(self.item(text, 2), ["   reopened: the check still finds the old key",
                                                  f"   closes with: {action}",
                                                  "   answer: done or cannot, with a note"])

    def test_the_status_report_lists_a_task_of_either_kind_as_a_task(self) -> None:
        snap, cfg = load_factory()
        expected = status.render(snap, cfg)
        for r in snap["waiting"]:
            if r["kind"] == "step":
                r["kind"] = "task"
        self.assertEqual(status.render(snap, cfg), expected)
        self.assertIn("- task ACME-106", expected)

    def test_an_approval_a_merge_gate_and_a_secret_are_pages_with_no_answer_offered(self) -> None:
        text = self.render()
        self.assertEqual(self.item(text, 3),
                         ["   page: https://portal.example.com/approvals/3c9e1b5d-7f2a-4d8c-a0e6-4b1f9d3a7c62"])
        self.assertEqual(self.item(text, 4), ["   answered in the portal: acme/web#311 on ACME-106; not here"])
        self.assertEqual(self.item(text, 5),
                         ["   the error tracker's upload",
                          "   page: https://portal.example.com/secrets/request/1e5b9d3f-6a0c-4e2b-8f4d-7a3c1e5b9d08"])
        for n in (3, 4, 5):
            self.assertFalse(any("answer:" in ln for ln in self.item(text, n)))
        self.assertNotIn("work_item.gate.close", text)

    def test_a_page_needs_the_portal_address(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["platform_url"]
        with self.assertRaises(ValueError):
            self.render(snap)

    def test_nothing_waits_names_the_factory(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["waiting"] = []
        self.assertEqual(self.render(snap), "Factory: web (workspace acme; from this repository)\n"
                                            "Nothing waits on you in web.\n(list kind waiting, 13:45)\n")

    def test_the_people_queue_off_falls_back_to_questions_and_says_so(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["waiting"]
        snap["people_queue"] = "off"
        snap["unread"] = [{"source": "waiting", "reason": "the people queue is not switched on for this workspace"}]
        text = self.render(snap)
        lines = text.splitlines()
        self.assertEqual(lines[1], "The people queue is not switched on for this workspace, so only questions were read.")
        self.assertTrue(lines[2].startswith("1. question ACME-105 Q2: Split now"))
        self.assertNotIn("\n2. ", text)
        self.assertTrue(text.endswith("(list kind questions, 13:45)\n"))
        snap["questions"] = []
        self.assertIn("No question is waiting on you.\n", self.render(snap))

    def test_a_failed_waiting_read_lists_nothing(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["waiting"]
        snap["unread"] = [{"source": "waiting", "reason": "list kind waiting failed: timeout"}]
        text = self.render(snap)
        self.assertIn("what waits on you could not be read (list kind waiting failed: timeout); nothing is listed.",
                      text)
        self.assertNotIn("\n1. ", text)

    def answered(self, question: dict | None = None, step: dict | None = None, kind: str = "step") -> dict:
        snap = copy.deepcopy(self.snapshot)
        snap["waiting"] = [r for r in snap["waiting"] if r["kind"] not in ("question", "step", "task")]
        snap["answered"] = [
            {"kind": "question", "id": QUESTION_ID, "card": "ACME-105", "label": "Q2", "letter": "B",
             "reason": "billing lands first", "result": {"status": "answered", "answer": "B"},
             **(question or {})},
            {"kind": kind, "id": STEP_ID, "title": "Rotate the deploy key", "outcome": "done",
             "note": "rotated at 13:30", "result": {"stepId": STEP_ID, "status": "done"}, **(step or {})},
        ]
        return snap

    def test_read_back_confirms_both_answers_once_the_fresh_read_drops_them(self) -> None:
        text = self.render(self.answered())
        self.assertIn("Read back:\n- Answered B on ACME-105 Q2, reason kept: billing lands first\n"
                      "- Closed task Rotate the deploy key: done, note: rotated at 13:30\n", text)
        self.assertEqual(self.render(self.answered(kind="task")), text)

    def test_read_back_never_claims_an_answer_still_listed_or_refused(self) -> None:
        snap = self.answered(step={"refused": "Only a person at the step's level may answer it"})
        snap["waiting"] = copy.deepcopy(self.snapshot["waiting"])
        text = self.render(snap)
        self.assertIn("- ACME-105 Q2: not confirmed answered\n", text)
        self.assertIn("- refused: Only a person at the step's level may answer it; task Rotate the deploy key is "
                      "still open\n", text)
        snap = self.answered(question={"result": {"changed": False, "already_answered": "A"}})
        self.assertIn("- ACME-105 Q2 already answered A; yours is kept as a comment only\n", self.render(snap))

    def test_read_back_with_no_fresh_read_confirms_nothing(self) -> None:
        snap = self.answered()
        del snap["waiting"]
        snap["unread"] = [{"source": "waiting", "reason": "list kind waiting failed: timeout"}]
        text = self.render(snap)
        self.assertIn("- ACME-105 Q2: not confirmed answered\n", text)
        self.assertIn("- task Rotate the deploy key: not confirmed closed\n", text)


class FlowHealthLineTest(unittest.TestCase):
    """Task 11.3: the report's flow health line is the read's verdict and the reading's age, as the flow answer's
    first line; the skill sums no verdict of its own and keeps no staleness limit."""

    NOW = datetime(2026, 10, 10, 13, 45, tzinfo=timezone.utc)

    def row(self, state: str | None = "ok", named: tuple = (), **extra: object) -> dict:
        row = {"factory_id": "f1", "evaluated_at": "2026-10-10T13:40:00Z", "age_minutes": 5, "current": True,
               "silence_limit_minutes": 30,
               "verdict": None if state is None else {"state": state, "signals": list(named), "not_applicable": []},
               "signals": {"signals": {n: {"title": n.title(), "state": "breach"} for n in named}}}
        return {**row, **extra}

    def line(self, row: object) -> str:
        return status.flow_health_line(row, self.NOW, timezone.utc)

    def test_the_line_gives_the_reads_verdict_and_the_readings_age(self) -> None:
        self.assertEqual(self.line(self.row("ok")), "flow health: ok · reading 13:40, 5 min old")
        self.assertEqual(self.line(self.row("attention", ("a", "b"))),
                         "flow health: attention (A, B) · reading 13:40, 5 min old")

    def test_the_line_takes_the_verdict_as_given_and_sums_nothing(self) -> None:
        """A signal in breach but a stored verdict of paused: the line says paused, the read's word."""
        self.assertTrue(self.line(self.row("paused", ("a",))).startswith("flow health: paused (A)"))

    def test_a_reading_that_is_not_current_is_not_healthy(self) -> None:
        row = self.row(current=False, age_minutes=125, evaluated_at="2026-10-10T11:40:00Z",
                       verdict={"state": "unknown", "reason": "the reading is 125 minutes old"})
        self.assertEqual(self.line(row), "flow health: not current, the reading is 2 h old (11:40), past the "
                                         "30-minute silence limit; not reported healthy")

    def test_no_reading_yet(self) -> None:
        row = self.row(current=False, age_minutes=None, evaluated_at=None)
        self.assertEqual(self.line(row), "flow health: not current, the factory has no reading yet; not reported healthy")

    def test_a_row_that_does_not_say_current_is_not_current(self) -> None:
        row = self.row("ok")
        del row["current"]
        self.assertIn("not current", self.line(row))
        self.assertNotIn(": ok", self.line(row))

    def test_a_row_with_no_verdict_is_reported_as_having_none(self) -> None:
        self.assertEqual(self.line(self.row(None)),
                         "flow health: the read gives no verdict · reading 13:40, 5 min old; not reported healthy")

    def test_malformed_row_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            self.line([])
        for bad in ({"verdict": "ok"}, {"areas": []}, {"age_minutes": "5"},
                    {"signals": {"signals": ["a"]}}, {"incidents": {}}):
            with self.assertRaises(ValueError):
                self.line({**self.row(), **bad})

    def test_the_stale_setting_is_gone(self) -> None:
        self.assertNotIn("flow_stale_minutes", status.DEFAULTS)
        snapshot, _ = load_factory()
        snapshot["settings"]["flow_stale_minutes"] = "2"
        with self.assertRaises(ValueError):
            status.config_from(snapshot)

    def test_an_acknowledged_incident_says_when(self) -> None:
        when = lambda v: status.stamp(status.parse_ts(v), timezone.utc, self.NOW)  # noqa: E731
        self.assertEqual(status.incident_line({"id": "x", "signal": "merge-wait", "opened_at": "2026-10-10T12:00:00Z",
                                               "acknowledged_at": "2026-10-10T12:10:00Z"}, when),
                         "merge-wait — open since 12:00, acknowledged 12:10")


class FlowAnswerTest(unittest.TestCase):
    """Requirement "The status skill answers from the verdict" (flow-health-coverage, group 11): `status.py flow`
    answers a health question from the health read's row alone, leading with the read's verdict and age."""

    FLOW = FIXTURES / "flow-snapshot.json"

    def setUp(self) -> None:
        self.snapshot = json.loads(self.FLOW.read_text())

    def answer(self, snap: dict | None = None) -> str:
        snap = self.snapshot if snap is None else snap
        return status.render_flow(snap, status.config_from(snap))

    def not_current(self) -> dict:
        """The read's answer for a reading 45 minutes old: `current` false, the verdict and each area unknown."""
        snap = copy.deepcopy(self.snapshot)
        row = snap["flow_health"]
        reason = "the reading is 45 minutes old, past the 30-minute silence limit"
        row.update(evaluated_at="2026-10-10T13:00:00Z", age_minutes=45, current=False, reason=reason,
                   verdict={"state": "unknown", "reason": reason})
        row["areas"] = {a: {"state": "unknown", "reason": reason} for a in row["areas"]}
        return snap

    def test_a_health_question_answered_from_one_read(self) -> None:
        """Scenario "A health question, answered from one read": a current reading with one signal in breach. The
        answer names the factory, gives the verdict attention and the reading's age, and lists the area and signal
        in breach with its value in its unit, its threshold and the items it names; the reads are the
        repository-to-factory read and the health read, and no other."""
        self.assertEqual(self.answer(), "\n".join([
            "Factory: web (workspace acme; from this repository)",
            "flow health: attention (Review waiting) · reading 13:40, 5 min old · 1 not applicable",
            "- flow: attention",
            "  - Review waiting breach: 70 minutes (threshold 60 minutes) · acme/web#311 70 min · acme/api#42 64 min"
            " · acme/web#318 20 min · +1 more",
            "- not applicable: Loop heartbeat (the factory has no loop)",
            "incidents open:",
            "- Review waiting — open since 13:30, not acknowledged",
            "(list kind orchestrator_repo_factory, list kind flow_health, 13:45)",
        ]) + "\n")

    def test_the_answer_reads_nothing_else_in_the_snapshot(self) -> None:
        """Other sources in the snapshot (a separate incidents read, cards) change nothing: one read answers."""
        snap = copy.deepcopy(self.snapshot)
        snap["incidents"] = [{"id": "x", "signal": "other", "opened_at": "2026-10-10T10:00:00Z"}]
        snap["cards"] = [{"id": "ACME-1", "state": "Todo"}]
        snap["unread"] = [{"source": "incidents", "reason": "list kind incidents failed: timeout"}]
        self.assertEqual(self.answer(snap), self.answer())
        self.assertNotIn("list kind incidents", self.answer())

    def test_a_factory_not_settled_by_the_repository_names_the_health_read_alone(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["factory"]["source"] = "choice"
        self.assertTrue(self.answer(snap).endswith("(list kind flow_health, 13:45)\n"))

    def test_a_reading_that_is_not_current(self) -> None:
        """Scenario "A reading that is not current": the read answers `current` false; the answer says the reading
        is not current and how old it is, and does not call the factory healthy."""
        text = self.answer(self.not_current())
        self.assertEqual(text.splitlines()[1], "flow health: not current, the reading is 45 min old (13:00), past "
                                               "the 30-minute silence limit; not reported healthy")
        self.assertNotIn("healthy", text.replace("not reported healthy", ""))
        self.assertNotIn("- flow:", text)  # every area is unknown for the same reason; the first line says it

    def test_a_not_current_reading_with_a_stored_ok_is_still_not_current(self) -> None:
        snap = self.not_current()
        snap["flow_health"]["verdict"] = {"state": "ok", "signals": [], "not_applicable": []}
        self.assertIn("flow health: not current", self.answer(snap))

    def test_the_read_fails(self) -> None:
        """The health read returns an error: the answer says so and never calls the factory healthy."""
        snap = copy.deepcopy(self.snapshot)
        del snap["flow_health"]
        snap["unread"] = [{"source": "flow_health", "reason": "list kind flow_health failed: dependency_unavailable"}]
        self.assertEqual(self.answer(snap), "\n".join([
            "Factory: web (workspace acme; from this repository)",
            "flow health could not be read (list kind flow_health failed: dependency_unavailable); "
            "the factory is not reported healthy.",
            "(list kind orchestrator_repo_factory, 13:45)",
        ]) + "\n")

    def test_a_named_unread_reading_is_never_rendered_even_when_present(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["unread"] = [{"source": "flow_health", "reason": "no such factory in this workspace"}]
        self.assertIn("flow health could not be read (no such factory in this workspace)", self.answer(snap))
        self.assertNotIn("attention", self.answer(snap))

    def test_a_row_with_no_verdict(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        snap["flow_health"]["verdict"] = None
        snap["flow_health"].pop("areas")
        text = self.answer(snap)
        self.assertIn("flow health: the read gives no verdict · reading 13:40, 5 min old; not reported healthy", text)
        self.assertNotIn("Review waiting breach", text)  # no verdict, so no area or signal is listed as if it had one

    def test_a_signal_the_skill_does_not_know(self) -> None:
        """A signal the skill has never heard of is reported from the reading's own title, unit and area."""
        snap = copy.deepcopy(self.snapshot)
        row = snap["flow_health"]
        row["signals"]["signals"]["kettle-temp"] = {
            "title": "Kettle temperature", "unit": "degrees", "area": "galley", "state": "breach",
            "value": 101, "threshold": 99, "refs": [{"host": "h-7"}]}
        row["verdict"]["signals"].append("kettle-temp")
        row["areas"]["galley"] = {"state": "attention", "signals": ["kettle-temp"], "not_applicable": []}
        text = self.answer(snap)
        self.assertIn("flow health: attention (Review waiting, Kettle temperature)", text)
        self.assertIn("- galley: attention\n  - Kettle temperature breach: 101 degrees (threshold 99 degrees) · h-7\n",
                      text)

    def test_areas_worst_first_and_ok_areas_left_out(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        row = snap["flow_health"]
        row["signals"]["signals"]["queue-removals"]["state"] = "unknown"
        row["signals"]["signals"]["queue-removals"]["unknown_sources"] = ["pr-mirror"]
        row["areas"]["output"] = {"state": "unknown", "signals": ["queue-removals"], "not_applicable": []}
        lines = self.answer(snap).splitlines()
        self.assertLess(lines.index("- flow: attention"), lines.index("- output: unknown"))
        self.assertIn("  - Queue removals unknown: no value, sources not fresh: pr-mirror", lines)
        self.assertFalse(any(ln.startswith(("- capacity", "- person", "- machinery")) for ln in lines))

    def test_an_ok_verdict_with_no_incident(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        row = snap["flow_health"]
        row["verdict"] = {"state": "ok", "signals": [], "not_applicable": []}
        row["areas"] = {a: {"state": "ok", "signals": [], "not_applicable": []} for a in row["areas"]}
        row["incidents"] = []
        self.assertEqual(self.answer(snap).splitlines()[1:], [
            "flow health: ok · reading 13:40, 5 min old", "incidents open: none",
            "(list kind orchestrator_repo_factory, list kind flow_health, 13:45)"])

    def test_a_row_without_its_incidents_says_so_never_none(self) -> None:
        snap = copy.deepcopy(self.snapshot)
        del snap["flow_health"]["incidents"]
        text = self.answer(snap)
        self.assertIn("incidents open: not in the health read", text)
        self.assertNotIn("incidents open: none", text)

    def test_the_cli_flow_command(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            rc = status.main(["flow", "--snapshot", str(self.FLOW)])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue(), self.answer())

    def test_the_skill_text_routes_a_flow_question_to_the_health_read(self) -> None:
        text = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
        self.assertIn("## The flow answer", (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("`python3 scripts/status.py flow --snapshot <file>`", text)
        self.assertIn("flow health could not be read (<the read's error>)", text)
        self.assertIn("not reported healthy", text)
        self.assertNotIn("flow_stale_minutes", text)
        self.assertIn("## The flow answer", (SKILL / "references" / "sections.md").read_text(encoding="utf-8"))

    def test_the_skill_text_names_no_signal(self) -> None:
        """Task 11.4: the skill's text names no signal; titles, units and areas come from the reading."""
        names = set(json.loads(self.FLOW.read_text())["flow_health"]["signals"]["signals"])
        names |= set(json.loads(FACTORY_SNAPSHOT.read_text())["flow_health"]["signals"]["signals"])
        for doc in ("SKILL.md", "references/sections.md", "references/gather.md"):
            text = (SKILL / doc).read_text(encoding="utf-8")
            for name in sorted(names):
                self.assertNotIn(name, text, f"{doc} names the signal {name}")

    def test_a_reference_holds_identifiers_never_a_title(self) -> None:
        self.assertEqual(status.ref_text({"repo": "acme/web", "pr": 7, "title": "secret plan"}), "acme/web#7")
        self.assertEqual(status.ref_text({"repo": "acme/web"}), "acme/web")


class AdvisorLineTest(unittest.TestCase):
    """Factory-advisor group 14, "The status skill names open proposals": one Advisor line, three shapes."""

    def line(self, name: str) -> str:
        snap = json.loads((FIXTURES / f"{name}-snapshot.json").read_text())
        text = status.render(snap, status.config_from(snap))
        self.assertNotIn("advisor:", text)  # read, so never under Not read
        return section(text, "Advisor")

    def test_open_proposals_give_the_count_the_oldest_and_the_last_run(self) -> None:
        self.assertEqual(self.line("advisor-open"), "- 3 open, the oldest 9 days; last run 06:00, completed")

    def test_none_open_gives_the_last_run(self) -> None:
        self.assertEqual(self.line("advisor-none"), "- none open; last run Fri 9 Oct 06:00, nothing to propose")

    def test_an_advisor_that_is_off_says_so(self) -> None:
        self.assertEqual(self.line("advisor-off"), "- the advisor is off")

    def test_a_failed_read_is_named_not_guessed(self) -> None:
        snap, cfg = load_factory()
        snap["unread"] = [{"source": "advisor", "reason": "the read failed"}]
        text = status.render(snap, cfg)
        self.assertIn("- advisor: the read failed", text)
        self.assertNotIn("Advisor:", text)

    def test_past_proposals_are_not_counted_as_open(self) -> None:
        """The read returns past proposals after the open ones: an applied one 40 days old is neither counted nor the oldest."""
        snap = json.loads((FIXTURES / "advisor-open-snapshot.json").read_text())
        self.assertIn("applied", [r["state"] for r in snap["advisor"]["proposals"]])
        self.assertEqual(section(status.render(snap, status.config_from(snap)), "Advisor"),
                         "- 3 open, the oldest 9 days; last run 06:00, completed")

    def test_an_advisor_on_without_its_proposals_is_not_read(self) -> None:
        """A failed proposals read left out of the snapshot is named under Not read, never "none open"."""
        snap = json.loads((FIXTURES / "advisor-open-snapshot.json").read_text())
        del snap["advisor"]["proposals"]
        text = status.render(snap, status.config_from(snap))
        self.assertIn("- advisor: the proposals (advisor.proposals.list) are not in the snapshot; not read", text)
        self.assertNotIn("none open", text)
        self.assertNotIn("Advisor:", text)

    def test_an_advisor_without_its_state_is_not_read(self) -> None:
        snap = json.loads((FIXTURES / "advisor-open-snapshot.json").read_text())
        del snap["advisor"]["state"]
        text = status.render(snap, status.config_from(snap))
        self.assertIn("- advisor: the state (advisor.state.get) is not in the snapshot; not read", text)
        self.assertNotIn("Advisor:", text)

    def test_a_last_run_is_the_read_row_as_it_comes(self) -> None:
        """advisor.state.get passes the run's row through: its time is ended_at; a failed run's outcome is written as words."""
        when = lambda v: f"<{v}>"  # noqa: E731
        state = {"enabled": True, "last_run": {"started_at": "s", "ended_at": "e", "outcome": "failed",
                                               "proposals": None, "reason": "timeout"}}
        self.assertEqual(status.advisor_line({"proposals": [], "state": state}, when), "none open; last run <e>, failed")
        state["last_run"] = None
        self.assertEqual(status.advisor_line({"proposals": [], "state": state}, when), "none open; no run yet")


class RoleScorecardLineTest(unittest.TestCase):
    """Role scorecards group 10, "Scorecards on the platform MCP": one line per role, from the factory's own read."""

    PLANNER = {"template": "planner", "roles": ["Planner"], "window": "7d", "computed_at": "2026-10-10T06:00:00Z",
               "measures": {"first_time_ship": {"value": 0.8, "people": 0.65},
                            "rework_rounds": {"value": 1.2, "people": 0.5, "flag": "worse than people's"},
                            "wrong_already_built": {"value": 0}}}
    VERIFIER = {"template": "verifier", "roles": ["Verifier"], "window": "7d", "computed_at": "2026-10-10T06:00:00Z",
                "measures": {"settled_share": {"value": 0.32, "flag": "below 50%"}}}

    def render(self, rows) -> str:
        snap, cfg = load_factory()
        snap["role_scorecards"] = rows
        return status.render(snap, cfg)

    def test_a_planner_and_a_verifier_give_one_line_each_with_flags_by_name(self) -> None:
        text = self.render([self.PLANNER, self.VERIFIER])
        self.assertNotIn("role_scorecards:", text)  # read, so never under Not read
        self.assertEqual(section(text, "Role scorecards"), "\n".join([
            "- Planner (Planner): first-time SHIP 80% (people's 65%); flagged: rework_rounds",
            "- Verifier (Verifier): settled 32%; flagged: settled_share",
        ]))

    def test_too_few_people_is_said_not_turned_into_a_number(self) -> None:
        card = {**self.PLANNER, "measures": {"first_time_ship": {"value": 0.8, "people": "too few"}}}
        self.assertIn("first-time SHIP 80% (people's too few)", self.render([card]))

    def test_an_unreadable_headline_says_why(self) -> None:
        card = {**self.VERIFIER, "measures": {"settled_share": {"value": None, "unreadable": True, "reason": "read hit its bound"}}}
        self.assertIn("- Verifier (Verifier): settled unreadable (read hit its bound)", self.render([card]))

    def test_a_scorecard_older_than_a_day_is_not_current(self) -> None:
        old = {**self.VERIFIER, "computed_at": "2026-10-08T13:45:00Z"}
        fresh = {**self.PLANNER, "computed_at": "2026-10-09T14:00:00Z"}  # 23 h 45 min before the snapshot
        lines = section(self.render([old, fresh]), "Role scorecards").splitlines()
        self.assertTrue(lines[0].endswith("; not current (computed 2 d ago)"), lines[0])
        self.assertNotIn("not current", lines[1])

    def test_a_factory_with_no_scorecards_gives_no_line(self) -> None:
        text = self.render([])
        self.assertNotIn("Role scorecards", text)
        self.assertNotIn("role_scorecards", text)  # nothing to read is not a gap either

    def test_a_failed_read_is_named_not_guessed(self) -> None:
        snap, cfg = load_factory()
        snap["unread"] = [{"source": "role_scorecards", "reason": "not found"}]
        snap["role_scorecards"] = [self.PLANNER]
        text = status.render(snap, cfg)
        self.assertIn("- role_scorecards: not found", text)
        self.assertNotIn("Role scorecards:", text)

    def test_a_factory_snapshot_without_the_read_names_it_under_not_read(self) -> None:
        snap, cfg = load_factory()
        self.assertIn("- role_scorecards: not in the snapshot; not read", status.render(snap, cfg))


if __name__ == "__main__":
    unittest.main()
