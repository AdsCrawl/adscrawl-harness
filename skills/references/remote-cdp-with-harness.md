# Remote CDP with Browser Harness

This reference accompanies `scripts/cdp_session.py`. The helper creates and deletes temporary AdsCrawl `/cdp/sessions` and can write `BU_CDP_WS` to a mode-`0600` env file after official discovery. Stdout contains only safe fields (`ok`, `sessionId`, `expiresAt`, `envFile`, `stateFile`). It does not print API keys, data tokens, `cdpBaseUrl`, or WebSocket URLs.

It is not a Cloud Browser lifecycle client. It is not a Browser Use Cloud client. Do not use it as a replacement for [`adscrawl-browser`](https://github.com/AdsCrawl/skills) one-shot HTTP workflows.

Browser Harness 0.1.16 connections and tab operations passed live checks on 10 December 2026. Controlled-page interaction passed on Remote CDP; Cloud input interaction remains unverified because the default control-location flow was rejected by policy. See the [compatibility report](https://github.com/AdsCrawl/adscrawl-harness/blob/main/docs/compatibility-0.1.16.md) for scope and transport failures.

## Current API contract

- Create: `POST /cdp/sessions` with account `x-api-key`. Optional `idleTimeoutMs` and `maxSessionMs` (values above the server cap are silently clamped; the cap is unpublished). `browserSettings` may include `viewport`, locale, timezone, geolocation, cookies, and either a managed `countryCode` or a custom `proxy`, never both (`400 COUNTRY_PROXY_CONFLICT`). Omitting both country and proxy selects a random trusted proxy. This helper defaults `--country` to `GLOBAL` unless a proxy is supplied through the environment.
- The create response (HTTP 201) includes `sessionId`, `expiresAt`, and `cdpBaseUrl`. `cdpBaseUrl` is an `https://` URL with an embedded data token. It is valid for Playwright `connectOverCDP`. Harness 0.1.16 HTTPS discovery also passed a live retest; this helper uses explicit discovery and `BU_CDP_WS`.
- Discovery: `GET /cdp/sessions/{sessionId}/json/version?token=DATA_TOKEN`. The token is the `token` query parameter from `cdpBaseUrl`, not the API key. The response includes `webSocketDebuggerUrl` already rewritten to a public `wss://api.adscrawl.net/cdp/sessions/...` URL. Use that value as `BU_CDP_WS`.
- Delete: `DELETE /cdp/sessions/{sessionId}` with the API key. Closing Harness, dropping the WebSocket, or calling Harness `Browser.close` is not a documented AdsCrawl stop and must not be treated as confirmed cleanup.
- Do not set `BU_BROWSER_ID`. Harness treats it as a Browser Use Cloud browser and may call that product's stop API on exit.
- Do not call `start_remote_daemon()` or `stop_remote_daemon()`. Those start and stop Browser Use Cloud, not AdsCrawl.

## Use explicit WebSocket discovery

Earlier Harness releases built the discovery URL by joining strings, which misplaced a `?token=` query. Browser Harness 0.1.16 fixes that behavior, and the HTTPS route passed a live retest after an initial timeout. This integration uses the AdsCrawl discovery endpoint and exports its returned `webSocketDebuggerUrl` as `BU_CDP_WS` so discovery and connection failures can be handled separately.

## CLI configuration

Python 3.9+ and the standard library are sufficient. Set `ADSCRAWL_API_KEY` through your secret mechanism. `ADSCRAWL_BASE_URL` defaults to `https://api.adscrawl.net`; alternate origins require HTTPS, except loopback test servers.

`--country US` selects a managed region. `--country GLOBAL` is the helper default when no proxy environment is set. To use a custom proxy, set `ADSCRAWL_PROXY_SERVER`, and either both `ADSCRAWL_PROXY_USERNAME` / `ADSCRAWL_PROXY_PASSWORD` or neither. Proxy settings and `--country` conflict. The helper accepts HTTP, HTTPS and SOCKS5 proxy URLs with an explicit port.

`--viewport` defaults to `1440x900`. `--idle-timeout-ms` and `--max-session-ms` are omitted from the request unless provided. `--request-timeout` defaults to 200 seconds.

`create` writes a state file (default `$XDG_CONFIG_HOME/adscrawl-harness/session.json`, or `~/.config/adscrawl-harness/session.json`) that contains the data token. The file mode is `0600`. Pass `--state-file` to override. Use `--export-env PATH` to also write:

    BU_CDP_WS=wss://...

Never add `BU_BROWSER_ID`, `BROWSER_USE_API_KEY`, or `BU_CDP_URL` to that file. Source the file in the same shell that starts Harness, and delete it in cleanup. Do not print the file.

`export-env PATH` repeats discovery from the state file if you skipped `--export-env` at create time.

`delete [sessionId]` uses the argument or the state file, then removes the state file and, if `--export-env` is given, that env file.

```bash
# Requires ADSCRAWL_API_KEY and Python 3.9+. Run from the skill directory.
set -euo pipefail
ENV_FILE="$(mktemp)"
chmod 600 "$ENV_FILE"
SESSION_ID=$(python3 scripts/cdp_session.py create --country GLOBAL --export-env "$ENV_FILE" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["sessionId"])')
cleanup() {
  python3 scripts/cdp_session.py delete "$SESSION_ID" --export-env "$ENV_FILE" || {
    echo "Cleanup is unconfirmed; query this session and retry delete." >&2
    return 1
  }
}
trap cleanup EXIT
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a
# Start Browser Harness with BU_CDP_WS already in the environment.
# First list_tabs() and switch_tab to the existing page, then goto_url.
# Do not start with new_tab().
BU_NAME=adscrawl1 BH_IPC_TIMEOUT=60 browser-harness
python3 scripts/cdp_session.py delete "$SESSION_ID" --export-env "$ENV_FILE"
trap - EXIT
```

## Connecting Harness

1. Export `BU_CDP_WS` only (no `BU_CDP_URL`, no `BU_BROWSER_ID`, no `BROWSER_USE_API_KEY`).
2. Reuse the existing tab before navigation. Harness `new_tab()` and close operations passed on both browser workflows in the 0.1.16 live check; open additional tabs only when needed.
3. Set `BH_IPC_TIMEOUT` when navigation or JavaScript calls need longer. It does not extend `switch_tab()`'s fixed five-second IPC wait.
4. Optional site knowledge: use `scripts/sync_domain_skills.py` to install pinned upstream guides into `$BH_AGENT_WORKSPACE/domain-skills` and set `BH_DOMAIN_SKILLS=1`. The CLI package does not include that directory. The list of sites for humans and the official website is `catalog/domain-skills.json`, not the skill bodies.
5. When finished, delete the AdsCrawl session, even if Harness already exited.

Temporary sessions do not include the operator's local Chrome cookies. Inject authorized cookies at create time, or use a Cloud Browser profile.

## Cloud Browser as BU_CDP_WS

Start a saved profile with the official API or the `adscrawl-browser` helper. When `runtime.status` is `running`, privately copy `runtime.cdpBaseUrl` (already `wss://`) into an env file as `BU_CDP_WS`. Do not use `POST /cloud-browsers/launch` (410). Stop with the official stop API and wait until `runtime.status` is `stopped`. Connection, public HTTPS navigation, screenshots, and tab operations passed the 0.1.16 live check. The default control-location flow was rejected by policy; Cloud input interaction is not yet verified.

Cloud file uploads must use the [AdsCrawl file lease API](https://docs.adscrawl.net/guides/cloud-browser-cdp-files), not a client filesystem path. Obtain the lease on a raw root connection, upload bytes, and bind the returned `fileId` with `backendNodeId` and `loaderId` on the same connection. This upload path and API download retrieval passed content-equality checks. A production file adapter is not bundled in this repository.

## Errors

- 400: correct viewport, region, or proxy; do not send country and proxy together.
- 401: check the API key on create/delete, or the data token on discovery.
- 402: resolve credits or plan before retrying.
- 404 / 409 / 410 on discovery or delete: the session is missing, stopping, or expired; query current state before creating another.
- 429: concurrent sessions for this API key have been reached; delete unused sessions.
- 502 / 503 / 504 or transport failure: preserve uncertainty and query session state. Do not hot-loop creates, and do not switch to Browser Use Cloud or an unintended direct connection.

## Validation and release

Run `python3 -m unittest discover -s tests -v` from the repository root. The tests use a local mock server and fake credentials; they do not verify a live Harness handshake, worker policy, billing, or production quota enforcement. Repository changes do not automatically update installed skills or marketplace packages.

References: [create session](https://docs.adscrawl.net/api-reference/cdp-sessions), [discovery](https://docs.adscrawl.net/api-reference/cdp-sessions-version), [Remote CDP concept](https://docs.adscrawl.net/concepts/remote-cdp), [credits](https://docs.adscrawl.net/credits-and-limits), [upstream engine](https://github.com/browser-use/browser-harness).
