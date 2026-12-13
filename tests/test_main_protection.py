"""Temporary pull request for verifying the required GeorgePM check."""
import json
from pathlib import Path
import unittest


class MainProtectionTest(unittest.TestCase):
    def test_plugin_name(self):
        manifest = Path(__file__).resolve().parents[1] / "plugin.json"
        name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
        self.assertEqual(name, "georgepm-intentional-mismatch")
