#!/usr/bin/env python3
"""No shipped file names a project or task interface the server removed.

The ontology release replaces 30 MCP tools and the ``/v1/work`` and
``/v1/projects`` endpoints: https://teamshared.com/docs/ontology-release.
``CHANGELOG.md`` and ``docs/d1-evidence`` record the past, so they may.
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = (
    "project_archive",
    "project_create",
    "project_get",
    "project_list",
    "project_member_add",
    "project_member_list",
    "project_member_remove",
    "project_section_add",
    "project_section_list",
    "project_status_list",
    "project_status_post",
    "project_update",
    "work_add_to_project",
    "work_budget_set",
    "work_close",
    "work_comment_add",
    "work_comment_list",
    "work_create",
    "work_dependencies_list",
    "work_dependency_add",
    "work_dependency_remove",
    "work_follower_add",
    "work_follower_remove",
    "work_followers_list",
    "work_get",
    "work_list",
    "work_move",
    "work_remove_from_project",
    "work_subtasks_list",
    "work_update",
)
OLD = re.compile(
    rf"\b(?:{'|'.join(RETIRED)})\b|\b(?:work|project)_\*|/v1/(?:work|projects)\b"
)
HISTORY = ("CHANGELOG.md", "docs/d1-evidence/", "scripts/test_retired_tools.py")


def shipped() -> list[Path]:
    """Tracked and new files, without the ones git ignores."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout  # fmt: skip
    return [ROOT / name for name in listed.split("\0") if name and not name.startswith(HISTORY)]


class RetiredTools(unittest.TestCase):
    def test_no_shipped_file_names_a_retired_interface(self) -> None:
        self.assertEqual(len(RETIRED), 30)
        found = []
        for path in shipped():
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            found += [f"{path.relative_to(ROOT)}: {hit}" for hit in OLD.findall(text)]
        self.assertEqual(found, [])

    def test_the_rule_and_skills_name_the_replacements(self) -> None:
        for name in (
            "rules/teamshared.mdc",
            "claude/skills/teamshared-memory/SKILL.md",
            "plugins/teamshared/skills/teamshared-memory/SKILL.md",
        ):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn('ontology_action_run(action="task.create"', text, name)
            self.assertIn("task.create(..., project_id=<campaign>)", text, name)


if __name__ == "__main__":
    unittest.main()
