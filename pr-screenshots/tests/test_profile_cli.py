"""Profile parsing, placeholder shots, and Proof body edits."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(ROOT))

from pr_screenshots.attach import Attach
from pr_screenshots.placeholders import Placeholders
from pr_screenshots.profile import Profile


PROFILE = """
name: demo
shots:
  home:
    path: /
  detail:
    path: /items/{item_id}
  alias-home:
    alias: home
"""


class ProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "pr-screenshots.yaml").write_text(PROFILE, encoding="utf-8")
        self.profile = Profile.load(self.root, "")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_alias_uses_target_path(self) -> None:
        self.assertEqual(self.profile.shot_path("alias-home", {}), "/")

    def test_missing_placeholder_fails(self) -> None:
        with self.assertRaises(SystemExit):
            self.profile.shot_path("detail", {})

    def test_placeholder_expands(self) -> None:
        path = self.profile.shot_path("detail", {"item_id": "abc"})
        self.assertEqual(path, "/items/abc")

    def test_braces_in_js_are_left_alone(self) -> None:
        text = Placeholders().expand("keep {item_id}", {"item_id": "abc"})
        self.assertEqual(text, "keep abc")


class AttachTests(unittest.TestCase):
    def test_replaces_proof_images_and_keeps_notes(self) -> None:
        existing = "## Summary\nHi\n\n## Proof\nNote stays\n\n![old](./old.png)\n\n## Fix\nDone\n"
        body = Attach().body(existing, [("After — tasks light", "after-tasks-light.png")])
        self.assertIn("Note stays", body)
        self.assertIn("![After — tasks light](./after-tasks-light.png)", body)
        self.assertNotIn("old.png", body)
        self.assertIn("## Fix", body)


if __name__ == "__main__":
    unittest.main()
