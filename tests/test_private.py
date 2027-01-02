"""Tests of the releases of private repositories.

Most use a small local copy of the GitHub API. The LIVE one reads Desk Clock's
releases through the real API; it needs a token in GITHUB_TOKEN.
"""
import hashlib
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

import updater
from updater import GitHubError, Releases, github_get

TOKEN = "github_pat_TEST.1-2_3"   # some tokens have dots and hyphens
SETUP = b"MZ the installer"


class Server(ThreadingHTTPServer):
    """Answers with routes[path] = (status, body, {header: value})."""

    def __init__(self, token=None):
        super().__init__(("127.0.0.1", 0), Handler)
        self.token, self.routes, self.requests = token, {}, []
        self.url = f"http://127.0.0.1:{self.server_address[1]}"
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def stop(self):
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        server, sent = self.server, self.headers.get("Authorization")
        server.requests.append((self.path, dict(self.headers)))
        status, body, headers = server.routes.get(self.path, (404, b"{}", {}))
        if server.token and sent != f"Bearer {server.token}":
            # GitHub: 401 for a wrong token, 404 for a private repository without one
            status, body, headers = (401 if sent else 404), b"{}", {}
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Private(unittest.TestCase):
    def setUp(self):
        self.api, self.storage = Server(TOKEN), Server()
        self.addCleanup(self.api.stop)
        self.addCleanup(self.storage.stop)
        for patch in (mock.patch.object(updater, "API_URL", self.api.url),
                      mock.patch.dict(os.environ, {"no_proxy": "127.0.0.1"})):
            patch.start()
            self.addCleanup(patch.stop)
        self.api.routes["/repos/me/app"] = (200, b"{}", {})
        self.releases = Releases("me/app", "App-Setup-{version}.exe", token=TOKEN)

    def publish(self, files, state="uploaded"):
        assets = []
        for number, (name, content) in enumerate(files.items(), 1):
            assets.append({"id": number, "name": name, "state": state})
            self.storage.routes[f"/file{number}"] = (200, content, {})
            self.api.routes[f"/repos/me/app/releases/assets/{number}"] = (
                302, b"", {"Location": f"{self.storage.url}/file{number}"})
        release = json.dumps({"tag_name": "v1.2.0", "body": "## New\n- a",
                              "assets": assets}).encode()
        for which in ("latest", "tags/v1.2.0"):
            self.api.routes[f"/repos/me/app/releases/{which}"] = (200, release, {})

    def publish_all(self, checksum=None):
        checksum = checksum or hashlib.sha256(SETUP).hexdigest()
        self.publish({"App-Setup-1.2.0.exe": SETUP,
                      "SHA256SUMS.txt": f"{checksum}  App-Setup-1.2.0.exe\n".encode()})

    def test_download(self):
        self.publish_all()
        self.assertEqual(self.releases.latest_tag(), "v1.2.0")
        self.assertEqual(self.releases.missing_files("v1.2.0"), [])
        self.assertEqual(self.releases.release_notes("v1.2.0"), "NEW\n• a")
        path = self.releases.download_installer("v1.2.0")
        self.addCleanup(os.remove, path)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), SETUP)

    def test_token_not_sent_to_the_storage(self):
        self.publish_all()
        os.remove(self.releases.download_installer("v1.2.0"))
        self.assertEqual(len(self.storage.requests), 2)
        for _, headers in self.storage.requests:
            self.assertNotIn(TOKEN, str(headers))
            self.assertNotIn("authorization", [name.lower() for name in headers])

    def test_wrong_checksum(self):
        self.publish_all(checksum="0" * 64)
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            self.releases.download_installer("v1.2.0")
        self.assertFalse(os.path.exists(
            os.path.join(tempfile.gettempdir(), "App-Setup-1.2.0.exe")))

    def test_files_not_ready(self):
        self.publish({"SHA256SUMS.txt": b""})
        self.assertEqual(self.releases.missing_files("v1.2.0"), ["App-Setup-1.2.0.exe"])
        with self.assertRaisesRegex(RuntimeError, "App-Setup-1.2.0.exe"):
            self.releases.download_installer("v1.2.0")
        self.publish({"App-Setup-1.2.0.exe": SETUP, "SHA256SUMS.txt": b""}, state="starter")
        self.assertEqual(len(self.releases.missing_files("v1.2.0")), 2)

    def test_no_release(self):
        self.assertIsNone(self.releases.latest_tag())

    def test_no_access(self):
        del self.api.routes["/repos/me/app"]
        with self.assertRaisesRegex(GitHubError, "no access to me/app"):
            self.releases.latest_tag()

    def test_expired_token(self):
        self.releases.token = "github_pat_OLD"
        with self.assertRaisesRegex(GitHubError, "expired") as caught:
            self.releases.latest_tag()
        self.assertEqual(caught.exception.code, 401)

    def test_malformed_token_is_not_quoted(self):
        for token in ("", "secret\n", "secret secret", "sécret"):
            with self.assertRaises(GitHubError) as caught:
                github_get("/user", token)
            self.assertEqual(str(caught.exception), "the GitHub token is missing or malformed")
        self.assertEqual(self.api.requests, [])

    def test_no_token(self):
        with self.assertRaises(GitHubError) as caught:
            github_get("/repos/me/app")
        self.assertEqual(caught.exception.code, 404)
        self.assertNotIn("Authorization", self.api.requests[0][1])


@unittest.skipUnless(os.environ.get("GITHUB_TOKEN"), "needs GITHUB_TOKEN")
class Live(unittest.TestCase):
    def test_same_as_without_token(self):
        args = ("tirlibibi17/desk-clock", "DeskClock-Setup-{version}.exe")
        public, private = Releases(*args), Releases(*args, token=os.environ["GITHUB_TOKEN"])
        tag = private.latest_tag()
        self.assertEqual(tag, public.latest_tag())
        self.assertEqual(private.missing_files(tag), [])
        with open(private.download_installer(tag), "rb") as f:
            self.assertEqual(f.read(2), b"MZ")


if __name__ == "__main__":
    unittest.main()
