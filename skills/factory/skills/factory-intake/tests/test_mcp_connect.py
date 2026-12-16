#!/usr/bin/env python3
"""When the platform MCP is missing, every factory skill tells the three cases apart, gives that case's
steps, checks again and carries on, instead of only stopping (SWC-19343). Lives beside
test_mcp_mode.py, which CI already runs:
``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-intake/tests``.

CI cannot prove a live connection; these are wording and manifest tests. The live check is
``/factory status`` with the MCP connected (MCP mode) and disabled (the connect steps)."""
from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
PLUGIN = SKILLS.parent
REPO = PLUGIN.parents[2]
FIVE = ("factory", "factory-intake", "factory-spec", "factory-status", "factory-troubleshoot")
REFERENCE = "references/connect-platform-mcp.md"


def text(name: str, rel: str = "SKILL.md") -> str:
    return (SKILLS / name / rel).read_text(encoding="utf-8")


class EverySkillConnectsFirst(unittest.TestCase):
    def test_each_skill_names_the_three_cases_and_points_at_its_own_reference(self) -> None:
        for name in FIVE:
            t = text(name)
            self.assertIn("**connect first**" if name != "factory" else "**Connect first** means", t, name)
            self.assertIn(f"`{REFERENCE}`", t, name)
            flat = " ".join(t.split())
            for case in ("connected", "set up but not signed in or not enabled" if name != "factory"
                         else "Set up, not signed in or not enabled", "not set up"):
                self.assertIn(case.lower(), flat.lower(), f"{name}: {case}")
            self.assertIn("check again", flat.lower(), name)
            self.assertIn("original request", flat, name)

    def test_each_skill_keeps_no_memory_fallback_and_no_token_in_chat(self) -> None:
        for name in FIVE:
            flat = " ".join(text(name).split())
            self.assertRegex(flat, r"(?i)never fall back to anything remembered", name)
            self.assertIn("never ask for a key or token in the conversation", flat, name)

    def test_the_old_stop_only_rule_is_gone(self) -> None:
        for name in FIVE:
            flat = " ".join(text(name).split())
            self.assertNotIn("MCP is needed and stop", flat, name)
            self.assertNotIn('"This needs the platform MCP."', flat, name)


class TheReference(unittest.TestCase):
    def setUp(self) -> None:
        self.t = text("factory", REFERENCE)
        self.flat = " ".join(self.t.split())

    def test_five_identical_copies_so_each_skill_works_alone(self) -> None:
        for name in FIVE[1:]:
            self.assertEqual(text(name, REFERENCE), self.t, f"{name}/{REFERENCE} drifted from factory's copy")

    def test_three_cases_each_with_a_first_line_that_names_it(self) -> None:
        for case in ("| **Connected** |", "| **Set up, not signed in or not enabled** |", "| **Not set up** |"):
            self.assertIn(case, self.t)
        self.assertIn('"The platform MCP is set up but not signed in (or: not enabled for this session)."', self.t)
        self.assertIn('"The platform MCP is not set up in this client."', self.t)
        self.assertIn("Say which case you found in your first line.", self.t)

    def test_steps_for_each_client(self) -> None:
        for section in ("## 2. Set up, not signed in or not enabled: the one step", "## 3. Not set up: the steps"):
            body = self.t.split(section, 1)[1].split("\n## ", 1)[0]
            for client in ("**Claude Code, terminal:**", "**Claude Code, desktop app:**", "**claude.ai:**"):
                self.assertIn(client, body, f"{section}: {client}")
        self.assertIn("`claude mcp add --transport http --scope user platform <address>`", self.t)
        self.assertIn("**Add custom connector**", self.t)

    def test_a_connect_prompt_in_the_conversation_is_used_when_offered(self) -> None:
        line = "**Any client that shows a connect prompt for the platform connector in this conversation:**"
        for section in ("## 2. Set up, not signed in or not enabled: the one step", "## 3. Not set up: the steps"):
            body = self.t.split(section, 1)[1].split("\n## ", 1)[0]
            self.assertIn(line, body, section)
        self.assertIn("the prompt exists only for a connector the organisation lists", self.flat)

    def test_the_plugins_server_with_an_empty_address_is_not_set_up(self) -> None:
        # The plugin always declares `platform`; with PLATFORM_URL empty `/mcp` lists a hostless,
        # failed server, which must not send the person to Authenticate (review of pull 125).
        self.assertIn("**An empty address is not set up.**", self.t)
        self.assertIn("the case is **Not set up**: give section 3's steps, never the **Authenticate** step", self.flat)
        self.assertIn("A platform server whose address has no host is **not** this case", self.flat)
        self.assertIn("or the only platform server is one with no host in its address.", self.flat)

    def test_the_address_is_read_never_written_or_remembered(self) -> None:
        self.assertIn("the workspace's portal address followed by `/api/mcp`", self.flat)
        self.assertIn("the `PLATFORM_URL` setting of the `factory` plugin", self.flat)
        self.assertIn("Never use an address from memory, from an earlier conversation or from a guess.", self.flat)
        # No host is written into the skill text: the only URL-shaped thing is the path.
        self.assertNotRegex(self.t, r"https?://")
        self.assertNotRegex(self.t, r"\b[a-z0-9-]+\.(com|io|dev|app|net|org|co)\b")

    def test_check_again_carry_on_and_bounded(self) -> None:
        self.assertIn("carry on with the person's **original request**", self.flat)
        self.assertIn("without asking them to repeat it", self.flat)
        self.assertIn("quote their original request back", self.flat)
        self.assertIn("Check again at most twice.", self.flat)

    def test_never_remembered_never_a_token(self) -> None:
        self.assertIn("Never fall back to anything remembered", self.flat)
        self.assertIn("Never ask for a key, token, password or credential in the conversation", self.flat)

    def test_an_agent_is_granted_not_signed_in(self) -> None:
        self.assertIn("a workspace admin grants the MCP to the agent", self.flat)


class ThePluginCarriesTheConnection(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))

    def test_the_plugin_declares_the_platform_server_at_the_configured_address(self) -> None:
        registration = json.loads((PLUGIN / self.manifest["mcpServers"]).read_text(encoding="utf-8"))
        server = registration["mcpServers"]["platform"]
        self.assertEqual(server, {"type": "http", "url": "${user_config.PLATFORM_URL}/api/mcp"})

    def test_the_registration_file_is_not_git_ignored(self) -> None:
        # The repo ignores every `.mcp.json` (a session's own config), so a file by that name would
        # pass the test above on disk and never ship.
        path = PLUGIN / self.manifest["mcpServers"]
        try:
            ignored = subprocess.run(["git", "check-ignore", "-q", str(path)], cwd=REPO, timeout=30).returncode
        except FileNotFoundError:
            self.skipTest("git is not installed")
        self.assertEqual(ignored, 1, f"{path.name} is git-ignored and would never be committed")

    def test_the_address_comes_set_to_the_hosted_portal_and_stays_optional(self) -> None:
        # SWC-19835 (Luke, 1 Dec 2026): a customer installs and only signs in. The setting defaults to
        # the hosted platform's portal: an https origin with no path (the server adds /api/mcp) and no
        # trailing slash. It stays optional so an own-instance organisation can change it.
        setting = self.manifest["userConfig"]["PLATFORM_URL"]
        self.assertRegex(setting["default"], r"^https://[a-z0-9.-]+\.[a-z]{2,}$")
        self.assertIs(setting["required"], False)
        for host in re.findall(r"https?://([^/\s)]+)", setting["description"]):
            self.assertTrue(host.endswith("example.com"), host)

    def test_the_guide_says_a_hosted_install_leaves_only_the_sign_in(self) -> None:
        guide = " ".join((PLUGIN / "skills" / "factory" / "references" / "connect-platform-mcp.md")
                         .read_text(encoding="utf-8").split())
        self.assertIn("comes set to the hosted platform's portal", guide)
        self.assertIn("installing the plugin leaves only the sign-in", guide)

    def test_the_description_says_it_needs_the_platform_mcp_in_one_line(self) -> None:
        self.assertTrue(self.manifest["description"].startswith("Needs the platform MCP"))
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        entry = next(p for p in market["plugins"] if p["name"] == "factory")
        self.assertTrue(entry["description"].startswith("Needs the platform MCP."))


if __name__ == "__main__":
    unittest.main()
