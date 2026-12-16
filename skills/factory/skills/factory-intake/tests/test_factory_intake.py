#!/usr/bin/env python3
"""Wording tests for factory-intake and factory-spec: each sliced card records its design check.
Run with ``python3 -m unittest discover -s skills/swarm-code/factory/skills/factory-intake/tests``."""
from __future__ import annotations

import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
LINES = ("Design check: matches", "Design check: differs: <what>, ruled by", "Design check: none cited")


class DesignCheckLine(unittest.TestCase):
    def test_intake_standard_requires_the_line(self):
        text = (SKILLS / "factory-intake" / "SKILL.md").read_text(encoding="utf-8")
        for line in LINES:
            self.assertIn(line, text)
        self.assertIn("no ruling is not filed", text)

    def test_spec_skill_and_cards_reference_require_the_line(self):
        for rel in ("factory-spec/SKILL.md", "factory-spec/references/cards.md"):
            text = (SKILLS / rel).read_text(encoding="utf-8")
            for line in LINES:
                self.assertIn(line, text, rel)


if __name__ == "__main__":
    unittest.main()
