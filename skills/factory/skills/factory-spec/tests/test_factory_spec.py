#!/usr/bin/env python3
"""Tests for factory-spec (SWC-7786): the vendored OpenSpec skills match their pin, the worked
example change has the shape the skill teaches and its cards cover every requirement, and the
portable skill carries no workspace facts. Stdlib unittest, no network; run with
``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-spec/tests``. CI also runs
``openspec validate --all --strict`` on the example and re-generates the vendored skills with the
pinned CLI to prove they are verbatim (.github/workflows/validate.yml)."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
REPO = SKILL.parents[4]
VENDOR = REPO / "skills" / "swarm-code" / "vendor" / "openspec"
EXAMPLE = SKILL / "assets" / "example" / "openspec"
CHANGE = EXAMPLE / "changes" / "add-board-export"
WORKFLOW = REPO / ".github" / "workflows" / "validate.yml"

CORE_SKILLS = {
    "openspec-propose", "openspec-explore", "openspec-apply-change",
    "openspec-update-change", "openspec-sync-specs", "openspec-archive-change",
}
REQUIREMENT_RE = re.compile(r"^### Requirement: (.+?)\s*$", re.MULTILINE)
SPEC_LINE_RE = re.compile(r"^`?Spec: openspec/changes/([a-z0-9-]+)(?: — (.+?))?`?\s*$", re.MULTILINE)
# Workspace facts that belong in spec.yaml, never in the portable skill (FR-2).
SWARM_FACTS = re.compile(r"\bluke\b|\bcody\b|tier-3|tier-2|hindsight|mac-studio|swarm-hub|\bSWC-\d", re.I)


def pinned_cli() -> str:
    return json.loads((VENDOR / "UPSTREAM.json").read_text(encoding="utf-8"))["npm"]


def requirements() -> dict[str, str]:
    """Requirement name -> its block, across every spec delta in the example change."""
    found: dict[str, str] = {}
    for spec in sorted((CHANGE / "specs").rglob("spec.md")):
        text = spec.read_text(encoding="utf-8")
        heads = list(REQUIREMENT_RE.finditer(text))
        for i, m in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            found[m.group(1)] = text[m.end():end]
    return found


class VendoredOpenSpec(unittest.TestCase):
    def test_core_profile_skills_present(self):
        present = {p.name for p in (VENDOR / "skills").iterdir() if (p / "SKILL.md").is_file()}
        self.assertEqual(present, CORE_SKILLS)

    def test_each_skill_generated_by_the_pinned_cli(self):
        version = pinned_cli().rsplit("@", 1)[1]
        for name in sorted(CORE_SKILLS):
            text = (VENDOR / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f'generatedBy: "{version}"', text, name)

    def test_upstream_pin_names_tag_commit_and_licence(self):
        upstream = json.loads((VENDOR / "UPSTREAM.json").read_text(encoding="utf-8"))
        self.assertEqual(upstream["tag"], "v" + pinned_cli().rsplit("@", 1)[1])
        self.assertRegex(upstream["commit"], r"^[0-9a-f]{12,40}$")
        self.assertEqual(upstream["license"], "MIT")
        self.assertIn("MIT License", (VENDOR / "LICENSE").read_text(encoding="utf-8"))

    def test_the_skills_pin_and_ci_use_the_same_cli(self):
        cli = pinned_cli()
        self.assertIn(f'openspec_cli: "{cli}"', (SKILL / "assets" / "cli-pins.yaml").read_text(encoding="utf-8"))
        self.assertIn(cli, WORKFLOW.read_text(encoding="utf-8"))


class ExampleChange(unittest.TestCase):
    def test_change_has_every_spec_driven_artifact(self):
        for name in (".openspec.yaml", "proposal.md", "design.md", "tasks.md"):
            self.assertTrue((CHANGE / name).is_file(), name)
        self.assertTrue(list((CHANGE / "specs").rglob("spec.md")))
        self.assertIn("schema: spec-driven", (EXAMPLE / "config.yaml").read_text(encoding="utf-8"))

    def test_every_requirement_has_a_full_scenario(self):
        reqs = requirements()
        self.assertTrue(reqs)
        for name, block in reqs.items():
            self.assertRegex(block, r"\b(SHALL|MUST)\b", name)
            self.assertIn("#### Scenario:", block, name)
            for scenario in block.split("#### Scenario:")[1:]:
                for word in ("**GIVEN**", "**WHEN**", "**THEN**"):
                    self.assertIn(word, scenario, f"{name}: scenario lacks {word}")

    def test_cards_cite_real_requirements_and_cover_all(self):
        """The Analyze step's coverage check: every Spec line names requirements that exist, and
        every requirement is cited by some card."""
        tasks = (CHANGE / "tasks.md").read_text(encoding="utf-8")
        lines = SPEC_LINE_RE.findall(tasks)
        self.assertTrue(lines, "tasks.md carries no Spec: lines")
        reqs = set(requirements())
        cited: set[str] = set()
        for change_id, names in lines:
            self.assertEqual(change_id, CHANGE.name)
            for name in filter(None, (n.strip() for n in names.split(";"))):
                self.assertIn(name, reqs)
                cited.add(name)
        self.assertEqual(cited, reqs)


class PortableSkill(unittest.TestCase):
    def test_no_workspace_facts_outside_the_bindings(self):
        for path in [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md"))]:
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertIsNone(SWARM_FACTS.search(line), f"{path.relative_to(SKILL)}:{i}: {line}")

    def test_every_file_the_skill_names_exists(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        named = set(re.findall(r"`((?:references|assets)/[^`*<]+?)`", text))
        self.assertTrue(named)
        for rel in named:
            self.assertTrue((SKILL / rel.rstrip("/")).exists(), rel)

    def test_skill_names_the_vendored_skills_it_wraps(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for name in re.findall(r"`(openspec-[a-z-]+)`", text):
            self.assertIn(name, CORE_SKILLS)


INTAKE = SKILL.parent / "factory-intake"
HOLD_MARKER = "`<!-- backlog-hold: <condition> (<who>, <date>) -->`"
HOLD_CHECK = "`python3 ops/prose_hold.py check --description-file <draft>`"


def flat(path: Path) -> str:
    """The file with its line wrapping undone, so a phrase reads the same wherever it breaks."""
    return " ".join(path.read_text(encoding="utf-8").split())


class HoldWording(unittest.TestCase):
    """Both filing skills write a hold the rails can read (a backlog-hold marker or a blockedBy
    relation, never prose) and run the factory's prose-hold check before filing. factory-intake is
    tested here because CI already discovers this folder and both skills ship in one plugin."""

    FILES = {
        "factory-intake SKILL.md": INTAKE / "SKILL.md",
        "factory-intake labels.md": INTAKE / "references" / "labels.md",
        "factory-spec SKILL.md": SKILL / "SKILL.md",
        "factory-spec cards.md": SKILL / "references" / "cards.md",
    }

    def test_every_filing_text_names_the_marker_the_relation_and_the_check(self):
        for label, path in self.FILES.items():
            text = flat(path)
            with self.subTest(file=label):
                self.assertIn(HOLD_MARKER, text)
                self.assertIn("`blockedBy`", text)
                self.assertIn("never a prose-only hold", text)
                self.assertIn(HOLD_CHECK, text)
                self.assertIn("exit 1 means a prose hold", text.lower())

    def test_the_references_say_a_held_card_is_filed_in_backlog_and_exit_2_is_no_pass(self):
        for label in ("factory-intake labels.md", "factory-spec cards.md"):
            text = flat(self.FILES[label])
            with self.subTest(file=label):
                self.assertIn("--has-blocked-by", text)
                self.assertIn("Exit 2 is a read or usage error, never a pass", text)
                self.assertRegex(text, r"lift rail reads (?:Backlog )?only")

    def test_skills_point_at_the_reference_that_carries_the_rule(self):
        self.assertIn('`references/labels.md`, "Holding a card"', flat(INTAKE / "SKILL.md"))
        self.assertIn('`references/cards.md`, "Holds"', flat(SKILL / "SKILL.md"))
        self.assertIn("## Holding a card", (INTAKE / "references" / "labels.md").read_text("utf-8"))
        self.assertIn("## Holds", (SKILL / "references" / "cards.md").read_text("utf-8"))


import contextlib
import importlib.util
import io
import tempfile

_spec = importlib.util.spec_from_file_location("waves", SKILL / "scripts" / "waves.py")
waves = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(waves)


def ten_group_tasks() -> str:
    """Ten groups: 1-3 need nothing, 4 needs 1, 5 needs 4, 6-10 need 2 (6 shares a surface with 1)."""
    out = ["# Tasks", ""]
    for n in range(1, 11):
        needs = {4: "1", 5: "4"}.get(n, "none" if n <= 3 else "2")
        out += [f"## {n}. Group {n}", f"Needs: {needs}"]
        if n in (1, 6):
            out.append("Touches: table:boards")
        out += [f"- [ ] {n}.1 do it", ""]
    return "\n".join(out)


class RollingWaves(unittest.TestCase):
    def test_ten_groups_file_three_cards_and_a_parent_checklist_of_ten(self):
        groups = waves.parse_groups(ten_group_tasks())
        self.assertEqual(len(groups), 10)
        first = waves.plan_wave(groups, filed=set(), merged=set())
        self.assertEqual([g["num"] for g in first], [1, 2, 3])
        lines = waves.checklist(groups, filed={1, 2, 3})
        self.assertEqual(len(lines), 10)
        self.assertTrue(all(line.startswith("- [ ] ") for line in lines))

    def test_next_wave_files_the_fourth_group_after_one_merge(self):
        groups = waves.parse_groups(ten_group_tasks())
        nxt = waves.plan_wave(groups, filed={1, 2, 3}, merged={1})
        self.assertEqual([g["num"] for g in nxt], [4])  # 5 needs 4; 6 needs 2 (unmerged)
        self.assertIn("- [x] 1. Group 1", waves.checklist(groups, {1, 2, 3}, {1}))

    def test_wave_size_caps_open_children_and_shared_surface_waits(self):
        groups = waves.parse_groups(ten_group_tasks())
        self.assertEqual(waves.plan_wave(groups, {1, 2, 3}, set()), [])
        # 2 merged: 6 needs only 2 but shares table:boards with open group 1, so it waits
        self.assertEqual([g["num"] for g in waves.plan_wave(groups, {1, 2, 3}, {2}, wave_size=5)], [7, 8, 9])
        self.assertEqual(waves.plan_wave(groups, {1, 2, 3}, {2}, wave_size=2), [])

    def test_refresh_rewrites_a_stale_path(self):
        card = "Change `ops/old/export.py` and `ops/keep.py`."
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "ops" / "new").mkdir(parents=True)
            (root / "ops" / "keep.py").write_text("")
            (root / "ops" / "new" / "export.py").write_text("")
            self.assertEqual(waves.stale_paths(card, root), ["ops/old/export.py"])
            fixed = waves.rewrite_paths(card, {"ops/old/export.py": "ops/new/export.py"})
            self.assertEqual(waves.stale_paths(fixed, root), [])
        self.assertIn("`ops/new/export.py` and `ops/keep.py`", fixed)

    def test_text_says_the_rules_and_the_default_wave_size(self):
        skill, cards = flat(SKILL / "SKILL.md"), flat(SKILL / "references" / "cards.md")
        for needle in ("next wave <feature parent>", "refresh <card>", "`wave_size`", "never in a comment"):
            self.assertIn(needle, skill)
        for needle in ("exactly one `tasks.md` group", "largest piece that can merge on its own", "as spec-kit wrote it", "## Rolling waves"):
            self.assertIn(needle, cards)
        self.assertIn("**`wave_size`** comes with the Project policy read (default 3 when it names none)", skill)
        self.assertTrue((SKILL / "scripts" / "waves.py").is_file())

    def test_wave_size_all_files_every_ready_group_and_bad_values_are_refused(self):
        groups = waves.parse_groups(ten_group_tasks())
        self.assertIsNone(waves.parse_wave_size("all"))
        self.assertEqual(waves.parse_wave_size(""), 3)
        self.assertEqual(waves.parse_wave_size("5"), 5)
        for bad in ("0", "-1", "lots"):
            with self.assertRaises(ValueError):
                waves.parse_wave_size(bad)
        # every group whose prerequisites are met: 1-3 (6-10 need 2, 4 needs 1)
        self.assertEqual([g["num"] for g in waves.plan_wave(groups, set(), set(), None)], [1, 2, 3])
        allready = [g["num"] for g in waves.plan_wave(groups, {1, 2, 3}, {1, 2, 3}, None)]
        self.assertEqual(allready, [4, 6, 7, 8, 9, 10])  # 5 waits on 4

    def test_the_docstring_usage_runs(self):
        with tempfile.TemporaryDirectory() as d:
            tasks = Path(d) / "tasks.md"
            tasks.write_text(ten_group_tasks(), encoding="utf-8")
            self.assertIn("--filed 1,2,3 --merged 1,2", waves.__doc__)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(waves.main(["plan", str(tasks), "--filed", "1,2,3", "--merged", "1,2"]), 0)
                self.assertEqual(waves.main(["plan", str(tasks), "--wave-size", "all"]), 0)
                self.assertEqual(waves.main(["plan", str(tasks), "--wave-size", "none"]), 2)
            first, second = out.getvalue().splitlines()
            self.assertEqual([g["num"] for g in json.loads(first)], [4, 6])
            self.assertEqual([g["num"] for g in json.loads(second)], [1, 2, 3])
            self.assertIn("wave_size must be a positive number or 'all'", err.getvalue())


SPECKIT_TASKS = """# Tasks: Board export

## Phase 1: Setup (Shared Infrastructure)
- [ ] T001 Create project structure
- [ ] T002 [P] Configure linting

## Phase 2: Foundational (Blocking Prerequisites)
- [ ] T003 Add the export table
- [ ] T004 [P] Add the export service

## Phase 3: User Story 2 - Scheduled export (Priority: P2)
- [ ] T010 [P] [US2] Schedule model

## Phase 4: User Story 1 - Export a board (Priority: P1) 🎯 MVP
- [ ] T005 [P] [US1] Contract test
- [ ] T006 [US1] Export endpoint
- [ ] T007 [US1] Export button

## Phase 5: User Story 3 - Export history (Priority: P3)
- [ ] T012 [US3] History list
- [ ] T013 [US3] History filter

## Phase 6: Polish & Cross-Cutting Concerns
- [ ] T020 Docs
"""


class SpecKitWaves(unittest.TestCase):
    def test_setup_and_foundational_are_filed_first(self):
        phases = waves.parse_groups(SPECKIT_TASKS)
        self.assertEqual([p["num"] for p in phases], [1, 2, 4, 3, 5, 6])  # stories by priority
        first = waves.plan_wave(phases, set(), set())
        self.assertEqual([p["num"] for p in first], [1, 2])  # every story needs both

    def test_stories_follow_in_priority_order_and_share_a_wave(self):
        phases = waves.parse_groups(SPECKIT_TASKS)
        nxt = waves.plan_wave(phases, {1, 2}, {1, 2})
        self.assertEqual([p["num"] for p in nxt], [4, 3, 5])  # P1, P2, P3; Polish waits
        self.assertEqual(waves.plan_wave(phases, {1, 2, 3, 4, 5}, {1, 2, 3, 4, 5})[0]["num"], 6)

    def test_the_checklist_lists_every_phase_with_its_task_ids(self):
        phases = waves.parse_groups(SPECKIT_TASKS)
        lines = waves.checklist(phases, filed={1, 2})
        self.assertEqual(len(lines), 6)
        self.assertIn("- [ ] 4. User Story 1 - Export a board (Priority: P1) 🎯 MVP — T005–T007", lines)
        self.assertIn("- [ ] 6. Polish & Cross-Cutting Concerns — T020", lines)
        self.assertEqual(waves.task_span(phases[0]), "T001–T002")


class ProjectFactoryFramework(unittest.TestCase):
    """The Project is settled first, its factory named, the framework read with its source and
    never inferred from the repo's folders; all three go in the read-back and the parent card."""

    def setUp(self):
        self.skill = flat(SKILL / "SKILL.md")

    def test_project_is_settled_first(self):
        self.assertIn("## Settle the Project, its factory and its framework (first, always)", self.skill)
        self.assertIn("else the single Project whose repos match the current repo's remote; else ask once",
                      self.skill)

    def test_the_factory_is_named(self):
        # Skill scopes group 15: the factory is the session's settled one, not worked out from the Project.
        flat = " ".join(self.skill.split())
        self.assertIn("**Its factory is the settled one** (Factory, above). Say which factory will build the cards "
                      "in the read-back.", flat)
        self.assertIn("never file into a factory the session is not on", flat)

    def test_framework_read_names_its_source_in_order(self):
        self.assertIn("the Project's own value, then its factory's, then the workspace's", self.skill)
        self.assertIn("(`project`, `factory` or `workspace`)", self.skill)
        self.assertIn("The Project's spec framework, gate mode and `wave_size`, each with where it came from",
                      self.skill)
        contract = json.loads((SKILL / "contract.json").read_text("utf-8"))
        self.assertIn("orchestrator.project_policy.get", contract["actions"])
        self.assertFalse(any("Project policy" in d for d in contract["direct"]))
        self.assertIn("`action_run` with `orchestrator.project_policy.get`", self.skill)

    def test_framework_is_never_inferred_from_folders(self):
        self.assertIn("Never infer the framework from the repo's folders", self.skill)
        self.assertNotIn("assume OpenSpec", self.skill)
        self.assertNotIn("use the current repo's `openspec/`", self.skill)

    def test_read_back_and_parent_card_carry_project_factory_framework(self):
        self.assertIn("The read-back starts with `Project:`, `Factory:` and "
                      "`Spec framework: <framework> (from <project|factory|workspace|asked>)`, "
                      "and the feature parent card carries the same three lines", self.skill)

    def test_speckit_waves_and_wave_size_all_in_the_text(self):
        for needle in ("Setup and Foundational go first", "user-story phases in priority order",
                       "`all` files every ready group at once", "re-read the feature folder's `tasks.md`"):
            self.assertIn(needle, self.skill)


HOLD_TASKS = """# Tasks

## 1. Core
Needs: none
Touches: a.py

## 2. Temporal trial
Needs: 1
Touches: b.py

## 3. Docs
Needs: 1
Touches: c.py
"""

HOLD_PARENT = """Project: P
Factory: F
Spec framework: OpenSpec (from project)
wave_size: 2

- [ ] 1. Core
- [ ] 2. Temporal trial <!-- group-hold: ABC-1 is Done (owner, 2026-12-02) -->
- [ ] 3. Docs
"""


class GroupHolds(unittest.TestCase):
    def groups(self, parent: str = HOLD_PARENT):
        groups = waves.parse_groups(HOLD_TASKS)
        holds, size = waves.parse_parent(parent)
        return waves.apply_holds(groups, holds), size

    def test_plan_skips_a_held_group_and_says_which_and_why(self):
        groups, _ = self.groups()
        report = waves.plan_report(groups, {1}, {1}, 3)
        self.assertEqual([g["num"] for g in report["file"]], [3])
        self.assertEqual(report["held"], [{"num": 2, "title": "Temporal trial",
                                           "condition": "ABC-1 is Done (owner, 2026-12-02)"}])
        self.assertEqual(report["status"], "ok")

    def test_all_remaining_groups_held_files_nothing_and_waits_on_the_owner(self):
        parent = HOLD_PARENT.replace("- [ ] 3. Docs", "- [ ] 3. Docs <!-- group-hold: 2026-12-31 has passed (owner, 2026-12-02) -->")
        groups, _ = self.groups(parent)
        report = waves.plan_report(groups, {1}, {1}, 3)
        self.assertEqual(report["file"], [])
        self.assertEqual(report["status"], "waiting-on-owner")

    def test_a_group_needing_a_held_one_counts_as_waiting(self):
        groups, _ = self.groups()
        groups[2]["needs"] = [2]
        report = waves.plan_report(groups, {1}, {1}, 3)
        self.assertEqual((report["file"], report["status"]), ([], "waiting-on-owner"))

    def test_a_hold_reads_whether_the_tracker_escaped_the_dot_or_not(self):
        hold = "- [ ] 2{dot} Temporal trial <!-- group-hold: ABC-1 is Done (owner, 2026-12-02) -->"
        for line in (hold.format(dot="."), hold.format(dot="\\."),
                     hold.format(dot=".").replace("- [ ]", "* [ ]"),
                     hold.format(dot="\\.").replace("- [ ]", "* [ ]")):
            with self.subTest(line=line):
                groups, _ = self.groups(HOLD_PARENT.replace("- [ ] 2. Temporal trial <!-- group-hold: ABC-1 is Done (owner, 2026-12-02) -->", line))
                self.assertEqual(waves.plan_report(groups, {1}, {1}, 3)["held"][0]["num"], 2)

    def test_open_children_mean_waiting_is_not_the_owners(self):
        groups, _ = self.groups()
        report = waves.plan_report(groups, {1, 3}, {1}, 3)
        self.assertEqual(report["status"], "ok")

    def test_the_heading_marker_holds_too_and_the_checklist_carries_it(self):
        marker = "<!-- group-hold: 2026-12-31 has passed (a, 2026-12-02) -->"
        groups = waves.parse_groups(HOLD_TASKS.replace("## 2. Temporal trial", "## 2. Temporal trial " + marker))
        self.assertEqual(groups[1]["title"], "Temporal trial")
        self.assertEqual([g["num"] for g in waves.plan_wave(groups, {1}, {1})], [3])
        self.assertIn(marker, waves.checklist(groups)[1])
        self.assertNotIn("group-hold", waves.checklist(groups, {1, 2}, {1, 2})[1])

    def test_ordering_last_with_needs_files_the_part_after_the_rest(self):
        tasks = HOLD_TASKS.replace("## 2. Temporal trial\nNeeds: 1", "## 2. Temporal trial\nNeeds: 1, 3")
        groups = waves.parse_groups(tasks)
        self.assertEqual([g["num"] for g in waves.plan_wave(groups, {1}, {1})], [3])
        self.assertEqual([g["num"] for g in waves.plan_wave(groups, {1, 3}, {1, 3})], [2])

    def test_the_parent_wave_size_line_is_the_default_and_the_flag_wins(self):
        self.assertEqual(self.groups()[1], "2")
        with tempfile.TemporaryDirectory() as d:
            tasks, parent = Path(d) / "tasks.md", Path(d) / "parent.md"
            tasks.write_text(HOLD_TASKS, encoding="utf-8")
            parent.write_text(HOLD_PARENT.replace("wave_size: 2", "wave_size: 1"), encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(waves.main(["plan", str(tasks), "--parent", str(parent), "--filed", "1", "--merged", "1"]), 0)
                self.assertEqual(waves.main(["plan", str(tasks), "--parent", str(parent), "--filed", "1", "--merged", "1",
                                             "--wave-size", "5", "--report"]), 0)
            first, second = out.getvalue().splitlines()
            self.assertEqual([g["num"] for g in json.loads(first)], [3])
            self.assertEqual(json.loads(second)["status"], "ok")
            self.assertIn("held: group 2 (Temporal trial) until ABC-1 is Done", err.getvalue())

    def test_a_malformed_parent_wave_size_is_refused(self):
        with self.assertRaises(ValueError):
            waves.parse_wave_size(waves.parse_parent("wave_size: lots\n")[1])


class SpecAsksWhatShouldWait(unittest.TestCase):
    def test_the_clarify_step_always_asks_the_lettered_question(self):
        text = flat(SKILL / "SKILL.md")
        for needle in ("Always ask this one", "Is any part experimental, optional or to wait until the rest is done?",
                       "A) None. B) Split it into its own feature", "C) Keep it here as a held group",
                       "D) Keep it here, ordered last", "Recommend B for an experiment or a trial, D for a plain",
                       "<!-- group-hold: <condition> (<who>, <date>) -->", "`waiting-on-owner`",
                       "`wave_size: N` line"):
            self.assertIn(needle, text)
        self.assertNotIn("programme", text.lower())

    def test_intake_and_spec_read_one_shared_reference(self):
        a = (SKILL / "references" / "holds-and-filing.md").read_bytes()
        b = (INTAKE / "references" / "holds-and-filing.md").read_bytes()
        self.assertEqual(a, b)
        for skill in (SKILL, INTAKE):
            self.assertIn("references/holds-and-filing.md", flat(skill / "SKILL.md"))
        text = a.decode("utf-8")
        for needle in ("group-hold", "backlog-hold", "30 days", "register_overlaps", "request_key", "Read each card back"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
