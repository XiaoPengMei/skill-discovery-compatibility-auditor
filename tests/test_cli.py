from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
FIXTURES = Path(__file__).parent / "fixtures" / "repos"


class CliTests(unittest.TestCase):
    def test_cli_json_output_for_healthy_repo(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "skill_discovery_compatibility_auditor",
                "audit",
                str(FIXTURES / "healthy_repo"),
                "--json",
            ],
            capture_output=True,
            check=True,
            env={**os.environ, "PYTHONPATH": str(SRC_DIR)},
            text=True,
        )

        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["familyMatrix"][0]["family"], ".claude/commands/<name>.md")
        self.assertEqual(len(payload["items"]), 5)

    def test_cli_human_output_returns_failure_exit_code_for_broken_repo(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "skill_discovery_compatibility_auditor",
                "audit",
                str(FIXTURES / "broken_shapes"),
            ],
            capture_output=True,
            env={**os.environ, "PYTHONPATH": str(SRC_DIR)},
            text=True,
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL skill discovery compatibility audit", result.stdout)
        self.assertIn("wrong_file_shape", result.stdout)
        self.assertIn("missing_claude_projection", result.stdout)


if __name__ == "__main__":
    _ = unittest.main()
