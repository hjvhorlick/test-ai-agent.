"""Focused tests for generated-plugin validation and opt-in loading."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.plugin_loader import discover_plugins
from core.skill_safety import validate_skill_source
from actions import skill_forge as skill_forge_action

VALID = '''"""A tiny example skill."""
import json

PLUGIN = {
    "name": "custom_hello",
    "description": "Returns a friendly greeting.",
    "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}}},
}

def run(parameters, player=None, session_memory=None):
    name = parameters.get("name", "there")
    return "Hello " + str(name)
'''


class SkillSafetyTests(unittest.TestCase):
    def test_valid_plugin_is_accepted(self):
        metadata, error = validate_skill_source(VALID, expected_name="custom_hello")
        self.assertEqual(error, "")
        self.assertEqual(metadata["name"], "custom_hello")

    def test_rejects_unsafe_import(self):
        source = VALID.replace("import json", "import subprocess")
        _, error = validate_skill_source(source)
        self.assertIn("not allowed", error)

    def test_rejects_module_level_execution(self):
        source = VALID.replace('def run(parameters, player=None, session_memory=None):', 'print("startup")\n\ndef run(parameters, player=None, session_memory=None):')
        _, error = validate_skill_source(source)
        self.assertIn("Top-level", error)

    def test_rejects_dynamic_execution_and_unbounded_loop(self):
        source = VALID.replace('return "Hello " + str(name)', 'while True:\n        pass\n    return "Hello " + str(name)')
        _, error = validate_skill_source(source)
        self.assertIn("while-loops", error)
        source = VALID.replace('return "Hello " + str(name)', 'return eval("1 + 1")')
        _, error = validate_skill_source(source)
        self.assertIn("eval", error)

    def test_custom_skill_is_off_by_default_and_can_be_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundled = root / "plugins"
            custom = root / "custom_plugins"
            bundled.mkdir()
            custom.mkdir()
            (custom / "custom_hello.py").write_text(VALID, encoding="utf-8")
            logger = lambda _message: None
            with patch("core.plugin_loader.get_plugin_enabled", side_effect=lambda _name, default=True: default):
                registry = discover_plugins(bundled, set(), logger=logger, extra_dirs=[custom])
                rows = registry.list_for_ui()
                self.assertEqual(len(rows), 1)
                self.assertTrue(rows[0]["user_created"])
                self.assertFalse(rows[0]["enabled"])
                self.assertEqual(registry.get_tool_declarations(), [])
            with patch("core.plugin_loader.get_plugin_enabled", return_value=True):
                self.assertEqual(len(registry.get_tool_declarations()), 1)
                self.assertEqual(registry.run("custom_hello", {"name": "AI"}), "Hello AI")

    def test_forge_stages_generated_skill_without_enabling_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("actions.skill_forge._generate_skill", return_value=VALID):
                with patch("core.paths.data_dir", return_value=Path(tmp)):
                    result = skill_forge_action.skill_forge({"description": "say hello"})
            saved = Path(tmp) / "custom_plugins" / "custom_hello.py"
            self.assertTrue(saved.is_file())
            self.assertIn("not active yet", result)
            self.assertIn("Controls → Plugins", result)
            self.assertEqual(validate_skill_source(saved.read_text(encoding="utf-8"), "custom_hello")[1], "")

    def test_invalid_custom_skill_is_listed_broken_without_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            custom = root / "custom_plugins"
            custom.mkdir()
            (custom / "custom_hello.py").write_text(VALID.replace("import json", "import subprocess"), encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                registry = discover_plugins(root / "plugins", set(), logger=lambda _message: None, extra_dirs=[custom])
            row = registry.list_for_ui()[0]
            self.assertFalse(row["valid"])
            self.assertIn("not allowed", row["error"])
            self.assertTrue(row["user_created"])


if __name__ == "__main__":
    unittest.main()
