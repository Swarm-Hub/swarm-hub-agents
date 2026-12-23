#!/usr/bin/env python3
"""The factory skills on the platform MCP (control-surface slice 22; skills-drive tasks 8 to 12): each
skill's text carries the mode rule and its MCP-mode path. Lives beside factory-intake's own wording
tests, which CI already runs: ``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-intake/tests``.
scripts/skill_contract.py checks the names each skill uses against the platform's contract."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
ROUTED = ("factory-intake", "factory-spec", "factory-status", "factory-troubleshoot")


def text(name: str, rel: str = "SKILL.md") -> str:
    return (SKILLS / name / rel).read_text(encoding="utf-8")


class FrontDoorMode(unittest.TestCase):
    """The front door routes through MCP tools only; direct access is the platform pack's (skill scopes group 18)."""

    def setUp(self) -> None:
        self.t = text("factory")

    def test_connection_is_checked_before_anything_else(self) -> None:
        self.assertLess(self.t.index("## 0. Connect, before anything else"),
                        self.t.index("## 1. Settle the factory, then the Project"))

    def test_no_mcp_connects_first_and_an_agent_is_granted_the_mcp(self) -> None:
        # SWC-19343: no MCP no longer only stops; test_mcp_connect.py holds the cases.
        self.assertIn("| No platform MCP | **Connect first**: say the case you found (below) |", self.t)
        self.assertIn("grants it to the agent (or its role)", self.t)

    def test_projects_come_from_the_mcp_and_the_connection_is_handed_on(self) -> None:
        self.assertIn("List the workspace's Projects with `register_projects`", self.t)
        self.assertIn("**Hand the connection on.**", self.t)
        self.assertIn('"Mode: MCP"', self.t)


class FrontDoorFactory(unittest.TestCase):
    """Skill scopes group 15, spec factory-context: the front door settles one factory before its first
    read, names it first in every answer, and switches for the session only."""

    def setUp(self) -> None:
        self.t = text("factory")
        self.flat = " ".join(self.t.split())

    def test_the_four_sources_in_order_with_their_words(self) -> None:
        rows = [line for line in self.t.splitlines() if re.match(r"^\| [1-4] \|", line)]
        self.assertEqual([r.split("|")[1].strip() for r in rows], ["1", "2", "3", "4"])
        for row, words, read in zip(rows, ("your request", "your choice", "this repository", "your only factory"),
                                    ("orchestrator_factories", "the conversation itself",
                                     "orchestrator_repo_factory", "orchestrator_factories")):
            self.assertIn(f"`{words}`", row)
            self.assertIn(read, row)

    # Scenario: In a repository
    def test_the_repository_settles_it_and_the_first_answer_says_how_to_change_it(self) -> None:
        self.assertIn("`list` kind `orchestrator_repo_factory` with `repo` as `owner/name`", self.t)
        self.assertIn("`Factory: <name> (workspace <name>; from <source words>)`", self.t)
        self.assertIn('The first answer of a session adds, on the next line: `To change it, say "use factory '
                      '<name>"; that holds for this session only.`', self.flat)

    # Scenario: Several factories and nothing to go on
    def test_with_none_of_the_four_it_lists_and_asks_and_reads_nothing_first(self) -> None:
        self.assertIn("**With none of the four, ask.**", self.t)
        self.assertIn('ask "Which factory is this for?". Make no other read first, not even a status read', self.flat)
        self.assertLess(self.t.index("## 1. Settle the factory"), self.t.index("## 2. Work out the ask"))

    # Scenario: Switch
    def test_use_factory_x_switches_over_the_repository_from_your_choice(self) -> None:
        self.assertIn('"use factory X"', self.t)
        self.assertIn("X is the session's factory from then on, over the current repository, and its source words "
                      "are `your choice`", self.flat)

    # Scenario: A factory they cannot reach
    def test_an_unreachable_factory_is_no_such_factory_and_the_session_stays(self) -> None:
        self.assertIn('say "There is no such factory." and stay on the current one', self.flat)
        self.assertIn("never say it exists", self.flat)

    # Scenario: A new session
    def test_the_choice_lives_in_the_session_only(self) -> None:
        self.assertIn("no file, no setting, no memory, no write to the platform", self.flat)
        self.assertIn("A new session starts again from row 1, so in the same checkout the repository settles it "
                      "again", self.flat)

    # Scenario: All factories
    def test_all_factories_is_one_section_each_and_never_a_sum(self) -> None:
        self.assertIn("one section per factory, each with its own counts and cost", self.flat)
        self.assertIn("Never add a figure across factories", self.flat)

    def test_the_factory_is_handed_on_beside_the_mode(self) -> None:
        self.assertIn("`Factory: <name> (orchestratorId <id>; from <source words>)`", self.t)
        decl = json.loads(text("factory", "contract.json"))
        self.assertIn("list:orchestrator_factories", decl["kinds"])
        self.assertIn("list:orchestrator_repo_factory", decl["kinds"])

    # Scenario: Every read names the factory (each sub-skill takes it and passes it on)
    def test_each_sub_skill_takes_the_factory_and_names_it_first(self) -> None:
        shared = None
        for name in ROUTED:
            t = text(name)
            section = t[t.index("## Factory\n"):]
            section = section[:section.index("\n## ", 1)]
            if shared is None:
                shared = section
            self.assertEqual(section, shared, f"{name}: the Factory section differs from {ROUTED[0]}'s")
        flat = " ".join(shared.split())
        self.assertIn("Pass the factory's id as `orchestratorId` on every read below that takes one", flat)
        self.assertIn("Open every answer with `Factory: <name> (workspace <name>; from <source words>)`", flat)
        self.assertIn("reading nothing else first", flat)


class FrontDoorQuestions(unittest.TestCase):
    """Skill scopes group 17, spec factory-questions: the front door lists and answers the questions waiting
    on the caller, itself, from references/questions.md."""

    def setUp(self) -> None:
        self.t = text("factory")
        self.q = " ".join(text("factory", "references/questions.md").split())

    def test_the_route_row_points_at_the_reference_and_the_description_names_it(self) -> None:
        rows = [line for line in self.t.splitlines()
                if line.endswith("| **Questions** | this door, `references/questions.md` (no sub-skill) |")]
        self.assertEqual(len(rows), 1)
        self.assertIn("`/factory questions`", rows[0])
        self.assertIn("answer Q2 on <card> with B", rows[0])
        self.assertIn("itself it answers open questions ('/factory questions')", self.t.splitlines()[2])
        self.assertIn('A general "what needs me" stays a status question', " ".join(self.t.split()))

    def test_both_reads_name_the_factory_and_one_has_may_answer(self) -> None:
        self.assertIn("`list` kind `questions` twice, each with `orchestratorId` set to the settled factory's id", self.q)
        self.assertIn("with `may_answer` true", self.q)
        self.assertIn("without `may_answer`", self.q)
        self.assertIn("page each with `cursor`", self.q)

    def test_the_list_is_oldest_first_with_card_options_and_age(self) -> None:
        self.assertIn("oldest first: its card key and title, its `Q<n>`, the question, each lettered option, its age",
                      self.q)

    def test_nothing_waiting_gives_the_count_waiting_on_others(self) -> None:
        self.assertIn("No question is waiting on you", self.q)
        self.assertIn("all open questions (read 2) less those the caller may answer (read 1)", self.q)
        self.assertIn("An agent gets the same line", self.q)

    def test_answer_checks_the_letter_then_runs_the_action_after_the_preview(self) -> None:
        self.assertLess(self.q.index("Check the letter is one of the question's options before any call"),
                        self.q.index("`work_item.decision.answer`"))
        self.assertIn("`decision` as the row's `id`", self.q)
        self.assertIn("run it only after the person says yes", self.q)

    def test_read_back_before_it_is_called_answered(self) -> None:
        self.assertIn("only when both hold: the action's result says `status` answered with that letter, and a "
                      "fresh read", self.q)
        self.assertIn("already answered <letter>; yours is kept as a comment only", self.q)

    def test_a_refusal_is_reported_as_refused_and_the_question_as_open(self) -> None:
        self.assertIn("is reported as refused, in the platform's words, and the question as still open", self.q)
        self.assertIn("Never say it was answered", self.q)

    def test_contract_declares_the_read_and_the_action(self) -> None:
        decl = json.loads(text("factory", "contract.json"))
        self.assertIn("list:questions", decl["kinds"])
        self.assertIn("work_item.decision.answer", decl["actions"])


class OneMode(unittest.TestCase):
    """The five factory skills have one mode, the MCP (spec: "The factory skills have one mode")."""

    def test_each_routed_skill_takes_the_connection_and_connects_the_same_way(self) -> None:
        for name in ROUTED:
            t = text(name)
            self.assertIn("## Mode", t, name)
            self.assertIn("The `factory` skill hands you the connection.", t, name)
            self.assertIn("This skill has one mode, **MCP mode**", t, name)
            self.assertIn("no MCP means **connect first**", t, name)

    def test_no_skill_text_names_a_direct_mode_or_a_binding_file(self) -> None:
        # `.openspec.yaml` is OpenSpec's own change metadata, not a binding: the lookbehind keeps it out.
        banned = re.compile(r"(?i)direct mode|binding file|--config|(?<![\w.])"
                            r"(factory|intake|spec|status|troubleshoot)\.yaml")
        for name in ("factory", *ROUTED):
            folder = SKILLS / name
            for path in [folder / "SKILL.md", *sorted((folder / "references").glob("*.md")), folder / "contract.json"]:
                hit = banned.search(path.read_text(encoding="utf-8"))
                self.assertIsNone(hit, f"{path.relative_to(SKILLS)} names {hit and hit.group(0)!r}")

    def test_every_customer_facing_skill_declares_its_contract(self) -> None:
        for name in ("factory", *ROUTED):
            decl = json.loads(text(name, "contract.json"))
            self.assertTrue(decl["tools"], name)
            self.assertIsInstance(decl["direct"], list, name)


class IntakeFiling(unittest.TestCase):
    """Intake files cards through the card-filing action."""

    def setUp(self) -> None:
        self.t = text("factory-intake")

    def test_files_through_the_card_filing_action_never_a_tracker_tool(self) -> None:
        self.assertIn("Call `action_run` with `work_item.item.file`", self.t)
        self.assertIn("never by a tracker\ntool", self.t)
        self.assertIn("`request_key` set to the `Dedup key`", self.t)

    def test_a_late_same_hit_is_shown_and_asked_again_before_any_override(self) -> None:
        self.assertIn("**A same hit at filing time.**", self.t)
        self.assertIn("show it now and ask again before\n   anything else", self.t)
        self.assertIn("Never decide that override\n   yourself.", self.t)

    def test_register_read_id_is_sent_as_overlap_read(self) -> None:
        self.assertIn("Also send `overlap_read`: the `read_id` of the register read", self.t)
        self.assertIn("as `overlap_read`", text("factory-intake", "references/holds-and-filing.md"))
        self.assertIn("as `overlap_read`", text("factory-spec"))

    def test_an_agents_request_is_never_reported_as_filed(self) -> None:
        self.assertIn("never as a filed card", self.t)


class SpecFiling(unittest.TestCase):
    def test_register_through_the_mcp_and_cards_through_the_filing_action(self) -> None:
        t = text("factory-spec")
        self.assertIn("`register_overlaps` with the Project's id", t)
        self.assertIn("In MCP mode each card is one `action_run` call with `work_item.item.file`", t)

    def test_landing_opens_the_spec_pr_through_the_platform_action(self) -> None:
        t = text("factory-spec")
        self.assertIn("`repository.pull_request.open`", t)
        self.assertNotIn("The contract has no spec pull request action yet", t)
        decl = json.loads(text("factory-spec", "contract.json"))
        self.assertIn("repository.pull_request.open", decl["actions"])
        self.assertFalse(any(step.startswith("Landing a spec change") for step in decl["direct"]))


class StatusReads(unittest.TestCase):
    def test_answers_from_mcp_reads_and_names_each(self) -> None:
        t = text("factory-status")
        for read in ("`workspace_overview`", "`list` kind `work`", "`list` kind `stuck_cards`", "`list` kind `prs`"):
            self.assertIn(read, t)
        self.assertIn("**Name the read.**", t)
        self.assertIn("`read_via`", t)

    def test_a_failed_read_is_marked_not_read_never_guessed(self) -> None:
        t = text("factory-status")
        self.assertIn("**A failed read is not read.**", t)
        self.assertIn("Never fill it from a guess", t)


class TroubleshootFixes(unittest.TestCase):
    def setUp(self) -> None:
        self.t = text("factory-troubleshoot")

    def test_fixes_are_registry_actions_through_action_run(self) -> None:
        self.assertIn("**Fixes in MCP mode** are registry actions, each one `action_run` call", self.t)
        self.assertIn("| Re-home (change the delegate) | `work_item.item.assign` |", self.t)

    def test_a_fix_beyond_scope_reports_the_request_and_never_claims_it(self) -> None:
        self.assertIn("Report that request and that a workspace admin approves it in the portal, and do **not**\n  claim the fix was made.", self.t)

    def test_a_fix_inside_scope_reports_the_outcome_and_its_audit_row(self) -> None:
        self.assertIn("report both\n  (the platform writes the audit row for it)", self.t)


class ReadBackFiledCard(unittest.TestCase):
    """A filing is a card only once the read-back shows a tracker link and a state (SWC-19381)."""

    def test_filing_skills_read_the_card_back_and_stop_on_store_only(self) -> None:
        for name in ("factory-intake", "factory-spec"):
            t = " ".join(text(name).split())
            self.assertIn("`get` kind `work`", t, name)
            self.assertIn("tracker link (`url`) and a state", t, name)
            self.assertIn("in the platform's store only and not in the team's tracker", t, name)
            self.assertIn("give its key and id, and stop", t, name)
            self.assertIn("set no delegate, state or relation", t, name)
            self.assertIn("never implies the `Labels:` line was applied", t, name)

    def test_filing_call_carries_state_labels_repo_and_project(self) -> None:
        """SWC-24614: the filing action takes them, so the skills pass them and read them back."""
        for name in ("factory-intake", "factory-spec"):
            t = " ".join(text(name).split())
            self.assertIn("`state`, `labels`, `repo` and `project`", t, name)
            self.assertNotIn("takes no labels", t, name)
            self.assertIn("The read must also show the state", t.replace("must also show", "must also show") if name == "factory-intake" else t.replace("must also show", "must also show the state"), name)
            refs = " ".join(text(name, "references/holds-and-filing.md").split())
            self.assertIn("`state`, `labels`, `repo` and `project`", refs, name)
        decl = json.loads(text("factory-intake", "contract.json"))
        self.assertFalse(any("takes none, so" in d for d in decl["direct"]))

    def test_intake_sets_delegate_and_state_only_after_the_read_back(self) -> None:
        t = " ".join(text("factory-intake").split())
        self.assertLess(t.index("Read the card back (MCP mode)"), t.index("set\n    a named delegate with `work_item.item.assign`".replace("\n    ", " ")))

    def test_spec_files_no_further_card_after_a_store_only_filing(self) -> None:
        self.assertIn("file no further card of the change", " ".join(text("factory-spec").split()))

    def test_front_door_says_it_in_one_rule(self) -> None:
        self.assertIn("A filing is a card only once it is in the team's tracker", text("factory"))

    def test_contracts_declare_the_read_back(self) -> None:
        for name in ("factory-intake", "factory-spec"):
            c = json.loads(text(name, "contract.json"))
            self.assertIn("get:work", c["kinds"], name)


if __name__ == "__main__":
    unittest.main()
