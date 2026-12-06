#!/usr/bin/env python3
"""AdsCrawl temporary CDP session CLI for Browser Harness; only safe fields reach stdout."""

import argparse
import http.client
import ipaddress
import json
import math
import os
import re
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

SAFE_CODES = frozenset("""
PROXY_REQUIRED INVALID_PROXY COUNTRY_PROXY_CONFLICT
INSUFFICIENT_CREDITS PAID_PLAN_REQUIRED
SESSIONS_PER_API_KEY_LIMIT_REACHED
""".split())
SESSION_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,128}")
ENV_LINE_RE = re.compile(r"^BU_CDP_WS=wss://")


class LifecycleError(Exception):
    """A diagnostic constructed locally without secret-bearing server data."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward X-API-Key to a redirect destination.


def origin(value):
    try:
        url = urllib.parse.urlsplit(value)
        loopback = url.hostname == "localhost"
        if not loopback:
            try:
                loopback = ipaddress.ip_address(url.hostname).is_loopback
            except ValueError:
                pass
        valid = (
            url.hostname and not url.username and not url.password
            and not url.query and not url.fragment and url.path in ("", "/")
            and (url.scheme == "https" or (url.scheme == "http" and loopback))
        )
        if url.port is not None and not 1 <= url.port <= 65535:
            valid = False
        if not valid:
            raise ValueError
    except (ValueError, TypeError):
        raise LifecycleError(
            "ADSCRAWL_BASE_URL must be a trusted HTTPS origin (HTTP only on loopback)."
        ) from None
    return value.rstrip("/")


def proxy_from_env():
    server = os.environ.get("ADSCRAWL_PROXY_SERVER", "")
    username = os.environ.get("ADSCRAWL_PROXY_USERNAME")
    password = os.environ.get("ADSCRAWL_PROXY_PASSWORD")
    try:
        url = urllib.parse.urlsplit(server)
        if (url.scheme not in {"http", "https", "socks5"} or not url.hostname
                or not url.port or url.username is not None or url.password is not None
                or url.path not in ("", "/") or url.query or url.fragment
                or any(c.isspace() for c in server)):
            raise ValueError
    except ValueError:
        raise LifecycleError(
            "Set ADSCRAWL_PROXY_SERVER to an HTTP, HTTPS or SOCKS5 URL with an explicit port."
        ) from None
    proxy = {"server": server}
    if username is not None or password is not None:
        if not username or not password or not username.strip() or not password.strip():
            raise LifecycleError("Provide both proxy username and password, or omit both.")
        proxy.update(username=username, password=password)
    return proxy


def identifier(value):
    if not isinstance(value, str) or not SESSION_ID_RE.fullmatch(value):
        raise LifecycleError("Invalid session ID.")
    return value


def default_state_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "adscrawl-harness", "session.json")


def parse_viewport(value):
    try:
        width, height = value.lower().split("x", 1)
        width_i, height_i = int(width), int(height)
        if width_i > 0 and height_i > 0:
            return {"width": width_i, "height": height_i}
    except (TypeError, ValueError):
        pass
    raise argparse.ArgumentTypeError("must be WIDTHxHEIGHT with positive integers")


def positive_int(value):
    try:
        result = int(value)
        if result > 0:
            return result
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("must be a positive integer")


def positive_float(value):
    try:
        result = float(value)
        if math.isfinite(result) and result > 0:
            return result
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("must be a finite positive number")


def token_from_cdp_base_url(cdp_base_url, session_id):
    if not isinstance(cdp_base_url, str):
        raise LifecycleError("Create response was missing a usable CDP base URL.")
    parts = urllib.parse.urlsplit(cdp_base_url)
    token = urllib.parse.parse_qs(parts.query).get("token", [None])[0]
    if not token or any(c.isspace() for c in token):
        raise LifecycleError("Create response was missing a usable data token.")
    # Reject clearly different hosts later at request time; here only parse.
    if session_id not in parts.path:
        raise LifecycleError("Create response CDP base URL did not match the session ID.")
    return token


def write_private_file(path, data):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        os.replace(tmp, path)
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_state(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        raise LifecycleError("Session state file is missing or invalid.") from None
    if not isinstance(data, dict):
        raise LifecycleError("Session state file is missing or invalid.")
    return {
        "sessionId": identifier(data.get("sessionId")),
        "token": data.get("token"),
        "expiresAt": data.get("expiresAt"),
    }


def write_state(path, session_id, token, expires_at):
    if not isinstance(token, str) or not token or any(c.isspace() for c in token):
        raise LifecycleError("Refusing to store an invalid data token.")
    payload = {"sessionId": session_id, "token": token}
    if isinstance(expires_at, str) and expires_at:
        payload["expiresAt"] = expires_at
    write_private_file(path, json.dumps(payload, indent=2) + "\n")


def write_env(path, websocket_url):
    if not isinstance(websocket_url, str) or not websocket_url.startswith("wss://"):
        raise LifecycleError("Discovery did not return a wss WebSocket debugger URL.")
    if any(c.isspace() for c in websocket_url) or "\n" in websocket_url or "\r" in websocket_url:
        raise LifecycleError("Discovery returned an unsafe WebSocket URL.")
    # Only BU_CDP_WS. Never write BU_CDP_URL, BU_BROWSER_ID, or BROWSER_USE_API_KEY.
    body = "BU_CDP_WS=%s\n" % websocket_url
    if not ENV_LINE_RE.match(body.splitlines()[0]):
        raise LifecycleError("Discovery returned an unsafe WebSocket URL.")
    write_private_file(path, body)


def unlink_quiet(path):
    if path:
        try:
            os.unlink(path)
        except OSError:
            pass


class Client:
    def __init__(self, timeout):
        self.base = origin(os.environ.get("ADSCRAWL_BASE_URL", "https://api.adscrawl.net"))
        self.key = os.environ.get("ADSCRAWL_API_KEY", "")
        if not self.key or any(c.isspace() for c in self.key):
            raise LifecycleError("ADSCRAWL_API_KEY is required and must not contain whitespace.")
        self.timeout = timeout
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, method, path, body=None, expected=(200,), query=None, with_key=True):
        headers = {"Accept": "application/json"}
        if with_key:
            headers["X-API-Key"] = self.key
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode("utf-8")
        url = self.base + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        request = urllib.request.Request(url, data=payload, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                status = response.status
                raw = response.read()
                data = json.loads(raw.decode("utf-8")) if raw else {}
        except urllib.error.HTTPError as error:
            with error:
                try:
                    code = json.loads(error.read(65536)).get("code")
                except (ValueError, AttributeError, OSError, http.client.HTTPException):
                    code = None
                safe_code = code if isinstance(code, str) and code in SAFE_CODES else "API_ERROR"
                raise LifecycleError(
                    "HTTP %s %s; query session state before retrying mutations." % (error.code, safe_code)
                ) from None
        except (OSError, ValueError, urllib.error.URLError, http.client.HTTPException):
            raise LifecycleError(
                "Request failed or response was invalid; query session state before retrying mutations."
            ) from None
        if status not in expected or not isinstance(data, dict):
            raise LifecycleError("Unexpected API response; query session state to confirm the outcome.")
        return status, data

    def create(self, body):
        status, data = self.request("POST", "/cdp/sessions", body, expected=(201,))
        session_id = identifier(data.get("sessionId"))
        token = token_from_cdp_base_url(data.get("cdpBaseUrl"), session_id)
        expires_at = data.get("expiresAt") if isinstance(data.get("expiresAt"), str) else None
        return session_id, token, expires_at

    def discover(self, session_id, token):
        if not isinstance(token, str) or not token or any(c.isspace() for c in token):
            raise LifecycleError("A data token is required for discovery.")
        # Discovery is authorized by the data token, not the API key.
        _, data = self.request(
            "GET",
            "/cdp/sessions/%s/json/version" % session_id,
            expected=(200,),
            query={"token": token},
            with_key=False,
        )
        return data.get("webSocketDebuggerUrl")

    def delete(self, session_id):
        self.request("DELETE", "/cdp/sessions/%s" % session_id, expected=(200, 202, 204, 404, 410))
        return {"ok": True, "sessionId": session_id}


def build_create_body(args):
    has_proxy = any(
        name in os.environ
        for name in ("ADSCRAWL_PROXY_SERVER", "ADSCRAWL_PROXY_USERNAME", "ADSCRAWL_PROXY_PASSWORD")
    )
    if args.country and has_proxy:
        raise LifecycleError("Choose --country or proxy environment variables, not both.")
    settings = {"viewport": args.viewport}
    if has_proxy:
        settings["proxy"] = proxy_from_env()
    else:
        country = args.country if args.country is not None else "GLOBAL"
        if country != "GLOBAL" and not re.fullmatch(r"[A-Z]{2}", country):
            raise LifecycleError("--country must be GLOBAL or a two-letter uppercase code.")
        settings["countryCode"] = country
    body = {"browserSettings": settings}
    if args.idle_timeout_ms is not None:
        body["idleTimeoutMs"] = args.idle_timeout_ms
    if args.max_session_ms is not None:
        body["maxSessionMs"] = args.max_session_ms
    return body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-timeout", type=positive_float, default=200)
    parser.add_argument(
        "--state-file",
        help="Private JSON file for session ID and data token (mode 0600). Not printed.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="Create a temporary Remote CDP session")
    create.add_argument("--country", help="Managed country code (default GLOBAL without a proxy)")
    create.add_argument("--viewport", type=parse_viewport, default=parse_viewport("1440x900"))
    create.add_argument("--idle-timeout-ms", type=positive_int)
    create.add_argument("--max-session-ms", type=positive_int)
    create.add_argument("--export-env", help="Write BU_CDP_WS to this file (mode 0600)")

    export = commands.add_parser("export-env", help="Discover webSocketDebuggerUrl and write BU_CDP_WS")
    export.add_argument("env_file")

    delete = commands.add_parser("delete", help="Delete the temporary session and local secret files")
    delete.add_argument("session_id", nargs="?")
    delete.add_argument("--export-env", help="Also remove this env file after delete")

    args = parser.parse_args()
    state_file = args.state_file or default_state_file()
    try:
        client = Client(args.request_timeout)
        if args.command == "create":
            session_id, token, expires_at = client.create(build_create_body(args))
            write_state(state_file, session_id, token, expires_at)
            result = {"ok": True, "sessionId": session_id, "stateFile": state_file}
            if expires_at:
                result["expiresAt"] = expires_at
            if args.export_env:
                websocket = client.discover(session_id, token)
                write_env(args.export_env, websocket)
                result["envFile"] = args.export_env
        elif args.command == "export-env":
            state = read_state(state_file)
            websocket = client.discover(state["sessionId"], state["token"])
            write_env(args.env_file, websocket)
            result = {"ok": True, "sessionId": state["sessionId"], "envFile": args.env_file}
        else:
            session_id = identifier(args.session_id) if args.session_id else read_state(state_file)["sessionId"]
            result = client.delete(session_id)
            unlink_quiet(state_file)
            unlink_quiet(args.export_env)
        # Never include tokens, cdpBaseUrl, or WebSocket URLs in stdout.
        print(json.dumps(result))
        return 0
    except LifecycleError as error:
        print(str(error), file=sys.stderr)
        return 1
    except (AttributeError, TypeError, KeyError):
        print("Invalid API response; query session state.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
