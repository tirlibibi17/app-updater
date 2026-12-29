"""Tests of updater.py. Those marked LIVE read Desk Clock's real releases.

    pip install .
    python -m unittest discover tests
"""
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import updater
from updater import Releases, Updater, clean_child_env, markdown_to_text, parse_version

REPO, INSTALLER = "tirlibibi17/desk-clock", "DeskClock-Setup-{version}.exe"
OLD, OLD_TAG = "1.0.2", "1.0.2"


class Offline(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(parse_version("v1.2.3"), (1, 2, 3))
        self.assertEqual(parse_version("1.10.0"), (1, 10, 0))
        self.assertIsNone(parse_version("dev"))

    def test_notes(self):
        self.assertEqual(markdown_to_text("## New\n- **a** (abc1234)\n  - b"),
                         "NEW\n• a\n    – b")

    def test_environment(self):
        with mock.patch.dict(os.environ, {"_PYI_X": "1", "_MEIPASS2": "1"}):
            env = clean_child_env()
        self.assertNotIn("_PYI_X", env)
        self.assertNotIn("_MEIPASS2", env)
        self.assertEqual(env["PYINSTALLER_RESET_ENVIRONMENT"], "1")


class Live(unittest.TestCase):
    def setUp(self):
        self.releases = Releases(REPO, INSTALLER)

    def test_latest_and_files(self):
        tag = self.releases.latest_tag()
        self.assertGreater(parse_version(tag), parse_version(OLD))
        self.assertEqual(self.releases.missing_files(tag), [])
        self.assertEqual(self.releases.missing_files("0.0.0"),
                         ["DeskClock-Setup-0.0.0.exe", "SHA256SUMS.txt"])

    def test_download_error_names_the_file(self):
        with self.assertRaisesRegex(RuntimeError, "404.*SHA256SUMS.txt"):
            self.releases.download_installer("0.0.0")

    def test_wrong_checksum(self):
        name = INSTALLER.format(version=OLD)
        with mock.patch.object(Releases, "_checksums", return_value={name: "0" * 64}):
            with self.assertRaisesRegex(RuntimeError, "checksum"):
                self.releases.download_installer(OLD_TAG)
        self.assertFalse(os.path.exists(os.path.join(tempfile.gettempdir(), name)))

    def run_check(self, current, choice="install", installed=True):
        """A manual check by an app at version `current`."""
        offered, quits, messages = [], [], []

        def ask(latest, fetch_notes):
            offered.append(latest)
            return choice
        with tempfile.TemporaryDirectory() as folder:
            app = Updater("Desk Clock", REPO, current, INSTALLER,
                          os.path.join(folder, "state.json"), lambda: quits.append(1), ask=ask)
            app._message = lambda text, flags: messages.append(text)
            app.is_installed = lambda: installed
            with mock.patch.object(subprocess, "Popen") as popen, \
                    mock.patch.object(updater.webbrowser, "open") as browser:
                app._check(manual=True)
        return offered, quits, messages, popen, browser

    def test_update(self):
        offered, quits, messages, popen, _ = self.run_check(OLD)
        self.assertEqual((len(offered), len(quits), messages), (1, 1, []))
        command = popen.call_args[0][0]
        self.assertTrue(command[0].endswith(INSTALLER.format(version=offered[0])))
        self.assertIn("/RELAUNCH=1", command)
        with open(command[0], "rb") as f:
            self.assertEqual(f.read(2), b"MZ")

    def test_later(self):
        _, quits, _, popen, browser = self.run_check(OLD, choice="later")
        self.assertEqual(quits, [])
        popen.assert_not_called()
        browser.assert_not_called()

    def test_portable_opens_the_page(self):
        _, quits, _, popen, browser = self.run_check(OLD, installed=False)
        self.assertEqual(quits, [])
        popen.assert_not_called()
        browser.assert_called_once()

    def test_up_to_date(self):
        offered, _, messages, popen, _ = self.run_check("99.0.0")
        self.assertEqual(offered, [])
        self.assertIn("up to date", messages[0])
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
