from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures" / "repos"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

PACKAGE_NAME = "skill_discovery_compatibility_auditor"
if PACKAGE_NAME not in sys.modules:
    package = types.ModuleType(PACKAGE_NAME)
    package.__path__ = [str(SRC_DIR / PACKAGE_NAME)]
    sys.modules[PACKAGE_NAME] = package

AUDITOR_SPEC = importlib.util.spec_from_file_location(
    f"{PACKAGE_NAME}.auditor",
    SRC_DIR / PACKAGE_NAME / "auditor.py",
)
if AUDITOR_SPEC is None or AUDITOR_SPEC.loader is None:
    raise RuntimeError("failed to load auditor module for tests")
AUDITOR_MODULE = importlib.util.module_from_spec(AUDITOR_SPEC)
sys.modules[AUDITOR_SPEC.name] = AUDITOR_MODULE
AUDITOR_SPEC.loader.exec_module(AUDITOR_MODULE)
audit_path = AUDITOR_MODULE.audit_path


class AuditPathTests(unittest.TestCase):
    def test_healthy_repo_reports_all_supported_families_without_issues(self) -> None:
        report = audit_path(FIXTURES / "healthy_repo")

        self.assertTrue(report.ok)
        self.assertEqual(len(report.items), 5)

        matrix = {entry.family: entry for entry in report.family_matrix}
        self.assertEqual(matrix[".claude/commands/<name>.md"].loads, 1)
        self.assertEqual(matrix[".claude/skills/<name>/SKILL.md"].loads, 2)
        self.assertEqual(matrix[".agents/skills/<name>/SKILL.md"].loads, 1)
        self.assertEqual(matrix["AGENTS.md / AGENTS.override.md"].loads, 1)

        agent_skill = next(item for item in report.items if item.kind == "agent_skill")
        self.assertEqual(agent_skill.discovery_status, "loads")
        self.assertEqual(agent_skill.effective_identity, "portable-helper")
        self.assertEqual(agent_skill.issues, [])
        self.assertIn("matching native `.claude/skills` projection exists", " ".join(agent_skill.compatibility_notes))

    def test_broken_repo_flags_shape_description_and_projection_issues(self) -> None:
        report = audit_path(FIXTURES / "broken_shapes")

        self.assertFalse(report.ok)
        issue_codes = {issue.code for item in report.items for issue in item.issues}
        self.assertIn("wrong_file_shape", issue_codes)
        self.assertIn("wrong_skill_casing", issue_codes)
        self.assertIn("weak_description", issue_codes)
        self.assertIn("missing_claude_projection", issue_codes)

        blocked_paths = {item.path for item in report.items if item.discovery_status == "blocked"}
        self.assertIn(".claude/skills/bad-shape.md", blocked_paths)
        self.assertIn(".claude/skills/wrongcase-skill/skill.md", blocked_paths)

    def test_layered_agents_repo_flags_nested_instruction_stack(self) -> None:
        report = audit_path(FIXTURES / "layered_agents")

        self.assertFalse(report.ok)
        layered_items = [item for item in report.items if item.kind == "agents_instructions"]
        self.assertEqual(len(layered_items), 3)
        self.assertTrue(all(item.discovery_status == "loads" for item in layered_items))
        nested = [item for item in layered_items if any(issue.code == "nested_agents_layering" for issue in item.issues)]
        self.assertEqual(len(nested), 2)
        self.assertTrue(any("Layered with:" in " ".join(item.compatibility_notes) for item in nested))


if __name__ == "__main__":
    _ = unittest.main()
