"""Tests of tools/release_notes.py, in a small repository made for the test."""
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import release_notes  # noqa: E402


def commit(title, parents=1):
    return {"commit": {"message": title + "\n\nDetails"}, "parents": [{}] * parents}


class ReleaseNotes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q")
        self.commit("First version")
        self.git("tag", "1.0.0")
        self.git("tag", "1.0.1")               # nothing new in the app
        self.commit("New button")
        self.git("tag", "1.0.2")
        self.releases = {}                     # {tag: text}, as on GitHub
        environment = mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "me/app"})
        environment.start()
        self.addCleanup(environment.stop)
        api = mock.patch.object(release_notes, "gh_api", self.api)
        api.start()
        self.addCleanup(api.stop)

    @staticmethod
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], check=True)

    def commit(self, title):
        self.git("commit", "-q", "--allow-empty", "-m", title)

    def api(self, path):
        if path.startswith("repos/me/app/releases/tags/"):
            body = self.releases.get(path.rsplit("/", 1)[1])
            return None if body is None else {"body": body}
        if path == "repos/tirlibibi17/app-updater/compare/1.0.0...1.1.0":
            return {"commits": [commit("Older"), commit("Merge", 2), commit("Newer")]}
        return None

    def test_no_updater(self):
        notes = release_notes.build_notes("1.0.1")
        self.assertIn("No code changes since the previous release", notes)
        self.assertNotIn("updater", notes)

    def test_first_record(self):
        self.releases["1.0.0"] = "old notes"
        notes = release_notes.build_notes("1.0.1", updater="1.0.0")
        self.assertIn("contains app-updater 1.0.0", notes)
        self.assertIn("<!-- app-updater: 1.0.0 -->", notes)

    def test_only_the_updater_changed(self):
        self.releases["1.0.0"] = "<!-- app-updater: 1.0.0 -->"
        notes = release_notes.build_notes("1.0.1", updater="1.1.0")
        self.assertIn("- No changes in the app itself.\n\n## Shared updater\n\n"
                      "- app-updater: 1.0.0 to 1.1.0\n  - Newer\n  - Older\n", notes)
        self.assertNotIn("Merge", notes)

    def test_same_updater(self):
        self.releases["1.0.1"] = "<!-- app-updater: 1.1.0 -->"
        notes = release_notes.build_notes("1.0.2", updater="1.1.0")
        self.assertIn("New button", notes)
        self.assertNotIn("## Shared updater", notes)
        self.assertIn("<!-- app-updater: 1.1.0 -->", notes)

    def test_run_again(self):
        """Keeps the recorded version and the text written by hand."""
        self.releases["1.0.0"] = "<!-- app-updater: 1.0.0 -->"
        first = release_notes.build_notes("1.0.1", "By hand", updater="1.1.0")
        self.assertEqual(release_notes.build_notes("1.0.1", first), first)
        self.assertEqual(release_notes.build_notes("1.0.1", first, updater="2.0.0"), first)
        self.assertIn("## Notes\n\nBy hand", first)

    def test_github_not_reachable(self):
        with mock.patch.object(release_notes, "gh_api", return_value=None):
            notes = release_notes.build_notes("1.0.2", updater="1.1.0")
        self.assertIn("New button", notes)
        self.assertIn("contains app-updater 1.1.0", notes)


if __name__ == "__main__":
    unittest.main()
