#!/usr/bin/env python3
"""HTTP mock tests for scripts/cdp_session.py. No live AdsCrawl or Harness calls."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(ROOT, "skills", "scripts", "cdp_session.py")
FAKE_KEY = "test-adscrawl-key-not-real"
SESSION_ID = "6c3f7d14-7fe4-4c8e-9f1b-0b6d6f2fa2ef"
DATA_TOKEN = "data-token-not-an-api-key"
WS_URL = "wss://api.adscrawl.net/cdp/sessions/%s/devtools/browser/abc123?token=%s" % (
    SESSION_ID,
    DATA_TOKEN,
)
CDP_BASE = "https://api.adscrawl.net/cdp/sessions/%s?token=%s" % (SESSION_ID, DATA_TOKEN)


class MockState:
    def __init__(self):
        self.requests = []
        self.create_status = 201
        self.create_body = {
            "sessionId": SESSION_ID,
            "expiresAt": "2026-04-21T10:30:00.000Z",
            "cdpBaseUrl": CDP_BASE,
        }
        self.discover_status = 200
        self.discover_body = {"webSocketDebuggerUrl": WS_URL}
        self.delete_status = 200
        self.delete_body = {"ok": True}
        self.redirect = False


STATE = MockState()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return None
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _record(self, body=None):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        STATE.requests.append({
            "method": self.command,
            "path": parsed.path,
            "query": {key: values[0] if len(values) == 1 else values for key, values in query.items()},
            "key": self.headers.get("X-API-Key"),
            "body": body,
        })

    def _send(self, status, body):
        payload = json.dumps(body).encode("utf-8") if body is not None else b""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    def do_POST(self):
        body = self._read_json()
        self._record(body)
        if STATE.redirect:
            self.send_response(302)
            self.send_header("Location", "http://example.invalid/stolen")
            self.end_headers()
            return
        if self.path == "/cdp/sessions":
            self._send(STATE.create_status, STATE.create_body)
            return
        self._send(404, {"code": "NOT_FOUND"})

    def do_GET(self):
        self._record()
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/cdp/sessions/%s/json/version" % SESSION_ID:
            self._send(STATE.discover_status, STATE.discover_body)
            return
        self._send(404, {"code": "NOT_FOUND"})

    def do_DELETE(self):
        self._record()
        if self.path == "/cdp/sessions/%s" % SESSION_ID:
            self._send(STATE.delete_status, STATE.delete_body)
            return
        self._send(404, {"code": "NOT_FOUND"})


def start_server():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def run_cli(args, env, stdin=None):
    merged = os.environ.copy()
    merged.update(env)
    return subprocess.run(
        [sys.executable, SCRIPT, *args],
        capture_output=True,
        text=True,
        env=merged,
        input=stdin,
    )


class CdpSessionTests(unittest.TestCase):
    def setUp(self):
        STATE.__init__()
        self.server = start_server()
        self.host, self.port = self.server.server_address
        self.tmpdir = tempfile.TemporaryDirectory()
        self.state_file = os.path.join(self.tmpdir.name, "session.json")
        self.env_file = os.path.join(self.tmpdir.name, "harness.env")
        self.base_env = {
            "ADSCRAWL_API_KEY": FAKE_KEY,
            "ADSCRAWL_BASE_URL": "http://127.0.0.1:%s" % self.port,
            "HOME": self.tmpdir.name,
            "XDG_CONFIG_HOME": os.path.join(self.tmpdir.name, "config"),
        }

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmpdir.cleanup()

    def cli(self, *args, env=None):
        merged = dict(self.base_env)
        if env:
            merged.update(env)
        return run_cli(["--state-file", self.state_file, *args], merged)

    def test_missing_key(self):
        env = dict(self.base_env)
        env["ADSCRAWL_API_KEY"] = ""
        result = run_cli(["--state-file", self.state_file, "create"], env)
        self.assertEqual(result.returncode, 1)
        self.assertIn("ADSCRAWL_API_KEY", result.stderr)
        self.assertEqual(STATE.requests, [])

    def test_create_export_delete_happy_path(self):
        created = self.cli("create", "--country", "GLOBAL", "--export-env", self.env_file)
        self.assertEqual(created.returncode, 0, created.stderr)
        payload = json.loads(created.stdout)
        self.assertEqual(payload["ok"], True)
        self.assertEqual(payload["sessionId"], SESSION_ID)
        self.assertEqual(payload["expiresAt"], "2026-04-21T10:30:00.000Z")
        self.assertEqual(payload["envFile"], self.env_file)
        self.assertNotIn("token", json.dumps(payload))
        self.assertNotIn("cdpBaseUrl", json.dumps(payload))
        self.assertNotIn(DATA_TOKEN, created.stdout)
        self.assertNotIn(WS_URL, created.stdout)
        self.assertNotIn("BU_CDP_URL", created.stdout)

        mode = stat.S_IMODE(os.stat(self.env_file).st_mode)
        self.assertEqual(mode, 0o600)
        with open(self.env_file, encoding="utf-8") as handle:
            env_text = handle.read()
        self.assertEqual(env_text, "BU_CDP_WS=%s\n" % WS_URL)
        self.assertNotIn("BU_CDP_URL", env_text)
        self.assertNotIn("BU_BROWSER_ID", env_text)
        self.assertNotIn("BROWSER_USE_API_KEY", env_text)

        with open(self.state_file, encoding="utf-8") as handle:
            state = json.loads(handle.read())
        self.assertEqual(state["sessionId"], SESSION_ID)
        self.assertEqual(state["token"], DATA_TOKEN)
        self.assertEqual(stat.S_IMODE(os.stat(self.state_file).st_mode), 0o600)

        create_req = STATE.requests[0]
        self.assertEqual(create_req["method"], "POST")
        self.assertEqual(create_req["path"], "/cdp/sessions")
        self.assertEqual(create_req["key"], FAKE_KEY)
        self.assertEqual(create_req["body"]["browserSettings"]["countryCode"], "GLOBAL")
        self.assertEqual(create_req["body"]["browserSettings"]["viewport"], {"width": 1440, "height": 900})

        discover_req = STATE.requests[1]
        self.assertEqual(discover_req["method"], "GET")
        self.assertEqual(discover_req["path"], "/cdp/sessions/%s/json/version" % SESSION_ID)
        self.assertEqual(discover_req["query"]["token"], DATA_TOKEN)
        self.assertIsNone(discover_req["key"])

        deleted = self.cli("delete", SESSION_ID, "--export-env", self.env_file)
        self.assertEqual(deleted.returncode, 0, deleted.stderr)
        self.assertEqual(json.loads(deleted.stdout)["ok"], True)
        delete_req = STATE.requests[2]
        self.assertEqual(delete_req["method"], "DELETE")
        self.assertEqual(delete_req["path"], "/cdp/sessions/%s" % SESSION_ID)
        self.assertEqual(delete_req["key"], FAKE_KEY)
        self.assertFalse(os.path.exists(self.state_file))
        self.assertFalse(os.path.exists(self.env_file))

    def test_export_env_from_state_file(self):
        created = self.cli("create", "--country", "US")
        self.assertEqual(created.returncode, 0, created.stderr)
        self.assertEqual(len(STATE.requests), 1)
        exported = self.cli("export-env", self.env_file)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        with open(self.env_file, encoding="utf-8") as handle:
            self.assertTrue(handle.read().startswith("BU_CDP_WS=wss://"))
        discover_req = STATE.requests[1]
        self.assertEqual(discover_req["query"]["token"], DATA_TOKEN)
        self.assertNotEqual(discover_req["query"]["token"], FAKE_KEY)
        self.assertIsNone(discover_req["key"])

    def test_country_and_proxy_conflict(self):
        result = self.cli(
            "create",
            "--country",
            "US",
            env={
                "ADSCRAWL_PROXY_SERVER": "http://127.0.0.1:8080",
            },
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("not both", result.stderr)
        self.assertEqual(STATE.requests, [])

    def test_safe_error_code_only(self):
        STATE.create_status = 429
        STATE.create_body = {
            "code": "SESSIONS_PER_API_KEY_LIMIT_REACHED",
            "error": "CDP sessions per API key limit reached",
            "secret": DATA_TOKEN,
        }
        result = self.cli("create")
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 429 SESSIONS_PER_API_KEY_LIMIT_REACHED", result.stderr)
        self.assertNotIn(DATA_TOKEN, result.stderr)
        self.assertNotIn(DATA_TOKEN, result.stdout)

    def test_unknown_error_code_is_generic(self):
        STATE.create_status = 500
        STATE.create_body = {"code": "INTERNAL_LEAK", "token": DATA_TOKEN}
        result = self.cli("create")
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 500 API_ERROR", result.stderr)
        self.assertNotIn("INTERNAL_LEAK", result.stderr)
        self.assertNotIn(DATA_TOKEN, result.stderr)

    def test_does_not_follow_redirect(self):
        STATE.redirect = True
        result = self.cli("create")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(STATE.requests), 1)
        self.assertIn("query session state", result.stderr)

    def test_rejects_https_missing_from_non_loopback_base(self):
        result = run_cli(
            ["--state-file", self.state_file, "create"],
            {
                "ADSCRAWL_API_KEY": FAKE_KEY,
                "ADSCRAWL_BASE_URL": "http://example.com",
            },
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("ADSCRAWL_BASE_URL", result.stderr)

    def test_rejects_non_wss_discovery(self):
        STATE.discover_body = {"webSocketDebuggerUrl": "https://api.adscrawl.net/not-ws"}
        result = self.cli("create", "--export-env", self.env_file)
        self.assertEqual(result.returncode, 1)
        self.assertIn("wss", result.stderr)
        self.assertFalse(os.path.exists(self.env_file))


if __name__ == "__main__":
    unittest.main()
