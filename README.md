<p align="center">
  <a href="https://www.adscrawl.net/"><img src="assets/adscrawl-logo.svg" alt="AdsCrawl official logo" width="320"></a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="assets/harness.svg" alt="AdsCrawl Harness integration" width="64" height="64">
</p>

<h1 align="center">AdsCrawl Harness</h1>

<p align="center"><strong>Your coding agent. A browser on AdsCrawl.</strong></p>
<p align="center">Multi-step browser workflows through Browser Harness and remote CDP.</p>

<p align="center">
  <a href="https://www.adscrawl.net/">Website</a> ·
  <a href="https://docs.adscrawl.net/sdks/harness">Documentation</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#live-compatibility">Live test results</a> ·
  <a href="LICENSE">MIT license</a>
</p>

An Agent Skill that connects [Browser Harness](https://github.com/browser-use/browser-harness) to an AdsCrawl-hosted browser. Use it with Codex, Claude Code, Cursor, or Grok for page navigation, interaction, and workflows that span multiple steps.

For a single page of HTML, Markdown, structured data, or a screenshot, use [`adscrawl-browser`](https://github.com/AdsCrawl/skills) or the [HTTP API](https://docs.adscrawl.net/) instead.

## Quick start

You need an AdsCrawl API key, [uv](https://docs.astral.sh/uv/), and a coding agent that supports Agent Skills. The commands below install the skill for Codex in the shared local skills directory.

### Install the skill

```bash
set -e
git clone https://github.com/AdsCrawl/adscrawl-harness.git
cd adscrawl-harness

# Install the version used in the live compatibility check.
uv tool install --python 3.12 browser-harness==0.1.16

# Install the complete skills directory, including references and helpers.
SKILL_PARENT="$HOME/.agents/skills"
mkdir -p "$SKILL_PARENT"
test ! -e "$SKILL_PARENT/adscrawl-harness"
test ! -L "$SKILL_PARENT/adscrawl-harness"
ln -s "$PWD/skills" "$SKILL_PARENT/adscrawl-harness"
```

If the destination already exists, inspect that installation before replacing it. Open a new agent session if the skill is not discovered immediately.

### Provide your API key

Make `ADSCRAWL_API_KEY` available through the agent host's environment or secret manager. For a terminal-launched agent, export it before starting the agent. Keep the actual key out of prompts, source files, and shell history.

### Try a browser task

Send this to your agent:

```text
Use adscrawl-harness to open a temporary AdsCrawl Remote CDP session.
Visit https://www.selenium.dev/selenium/web/web-form.html and report
its title and visible form controls. Save a screenshot.

Use browser-harness 0.1.16. Discover the WebSocket URL and set BU_CDP_WS.
List the existing tabs and reuse one before navigating.
When finished, delete the AdsCrawl session and confirm it is no longer
active. Stop the task's Harness daemon and remove its temporary files,
including when an operation fails.
```

The agent uses [`skills/scripts/cdp_session.py`](skills/scripts/cdp_session.py) to create the session and discover its WebSocket endpoint. For direct CLI usage, follow the [complete connection and cleanup example](skills/references/remote-cdp-with-harness.md#cli-configuration).

A temporary Remote CDP session is billed while running. Disconnecting CDP or closing the Harness daemon does not stop the AdsCrawl session: the workflow must call the official delete endpoint and verify cleanup.

## How it connects

```mermaid
flowchart LR
  Agent["Your coding agent"] --> Skill["AdsCrawl Harness skill"]
  Skill --> Engine["Browser Harness 0.1.16"]
  Engine -->|"CDP WebSocket"| Browser["Browser hosted on AdsCrawl"]
  Skill -->|"Create / stop / verify"| API["AdsCrawl API"]
  API --> Browser
```

| Workflow | Use it for | Finish with |
| --- | --- | --- |
| Temporary Remote CDP | Short browser tasks in a fresh session | Delete the session; confirm it is absent |
| Cloud Browser | Work that needs a saved browser profile | Stop the browser; confirm `runtime.status` is `stopped` |
| Cloud file API | Upload bytes or retrieve downloaded files | Keep the file lease open during transfer; then close it and stop the browser |

AdsCrawl maintains this integration independently. It is not an official Browser Use product and is not affiliated with Browser Use. Browsers run on AdsCrawl; this skill does not start Browser Use Cloud sessions.

## Live compatibility

**Tested on 10 December 2026 with Browser Harness 0.1.16.** Core browser paths and the AdsCrawl-specific Cloud file API passed live checks. The remaining limitations below prevent a claim of complete compatibility.

| Capability | Temporary Remote CDP | Cloud Browser |
| --- | --- | --- |
| Connect over WebSocket | Passed | Passed |
| HTTPS endpoint discovery with a token | Passed on retest | Uses the supplied WebSocket endpoint |
| Navigate and read a page | Controlled page passed; public-page acceptance incomplete | Public HTTPS form passed |
| Click and type | Controlled page passed, including Chinese text | Default control-location flow rejected by CDP policy; input validation incomplete |
| Capture a screenshot | Passed | Passed |
| Open and close a new tab | Passed | Passed |
| Upload and download with the AdsCrawl file lease API | Not tested for this workflow | Passed; uploaded and downloaded bytes matched |
| Stop and verify cleanup | Passed | Passed |

Intermittent TLS/WebSocket failures occurred during the run. A first `switch_tab()` call also exceeded its fixed five-second wait; `BH_IPC_TIMEOUT` does not change that particular timeout. Site-specific domain guides, login persistence, sustained workloads, and large files were not validated.

Read the [detailed compatibility report](docs/compatibility-0.1.16.md) for the method, screenshots, observed failures, and cleanup evidence. The [machine-readable results](docs/validation/2026-12-10/results.json) contain no credentials or account resource IDs.

### Upload and download files

On Cloud Browser, implement `upload_file` through the [AdsCrawl file API](https://docs.adscrawl.net/guides/cloud-browser-cdp-files):

1. Call `AdsCrawl.getFileLease` on the **root CDP connection**.
2. Upload the bytes with the account API key, CDP token, connection ID, and lease ID; receive a `fileId`.
3. On a page session of that **same connection**, bind the file with `DOM.setFileInputFiles`, using `backendNodeId`, the current `loaderId`, and the `fileId`.
4. Retrieve completed downloads through the file API. Keep the leased connection open while transferring files.

This path passed live upload and download checks. Browser Harness's default local-path `upload_file()` is not the AdsCrawl implementation; its failure is an adapter mismatch, not a failure of AdsCrawl's file-transfer capability. This repository currently documents the integration contract; it does not yet ship a production file-transfer helper.

## Other agents and installation paths

| Agent | Local personal skill directory |
| --- | --- |
| Codex | `~/.agents/skills/adscrawl-harness` |
| Claude Code | `~/.claude/skills/adscrawl-harness` |
| Cursor / Grok Agents Window | `~/.agents/skills/adscrawl-harness` or `~/.cursor/skills/adscrawl-harness` |
| Grok Terminal | `~/.agents/skills/adscrawl-harness` or `~/.grok/skills/adscrawl-harness` |

Set `SKILL_PARENT` to the parent directory for your agent before running the installation commands. Install one copy per agent. Keep `SKILL.md`, `references/`, and `scripts/` together; the skill entry point is [`skills/SKILL.md`](skills/SKILL.md).

Local installation does not automatically reach cloud agents. [Grok Build](https://docs.grok.com/build/agents-window/skills) requires explicit Cloud Agents sync for user skills in `~/.cursor/skills/`. [Claude Code cloud sessions](https://code.claude.com/docs/en/skills) do not read your local `~/.claude/skills/`; use the documented account or repository installation for the intended session.

The engine is pinned to `browser-harness==0.1.16`. Domain guides are pinned separately to `83bd7548823fd9fee65463014a79c35ff338ec3d`; the browser checks do not certify those guides. The skill uses official discovery and `BU_CDP_WS`. `browser-harness-mcp` and `browser-use --cli-mcp` are separate from AdsCrawl MCP at `https://api.adscrawl.net/mcp`.

## Domain skills catalog

This repo does not vendor Browser Harness domain skill files. A metadata index is in [`catalog/domain-skills.json`](catalog/domain-skills.json), for the official AdsCrawl pages that introduce each site skill. Use the bundled sync helper to install the pinned upstream guides separately, then set `BH_DOMAIN_SKILLS=1`.

The helper downloads only the pinned GitHub source archive, verifies the bundled SHA-256, and installs the domain guides with `browser-harness-LICENSE` and `.adscrawl-source.json` inside `domain-skills`. It does not call AdsCrawl or start a billable browser. The default workspace matches the example below; set `BH_AGENT_WORKSPACE` if you use another directory.

Run from the cloned repository root. If you copied the skill instead, replace `skills/scripts/sync_domain_skills.py` with the installed skill's `scripts/sync_domain_skills.py` path. Its source manifest is bundled in `references/`, so the full Git checkout is not required.

```bash
set -e
# Run from the adscrawl-harness repository root. No AdsCrawl session is created.
export BH_AGENT_WORKSPACE="$HOME/.config/adscrawl-harness/domain-workspace"
python3 skills/scripts/sync_domain_skills.py
export BH_DOMAIN_SKILLS=1
```

An existing nonempty destination is left unchanged unless you add `--force` after reviewing its contents. The helper validates the new files before replacement and restores the old directory if replacement fails. If rollback itself fails, the error gives the preserved backup path. `--dest` must point to a directory named `domain-skills` without symlink parents. It never edits your shell startup files.

For an offline installation, add `--archive /path/to/reviewed-source.zip`; the same validation applies. To deliberately choose a different reviewed source, pass a full commit SHA with `--ref`. This overrides the bundled pin and may differ from the website catalog. Successful output reports the commit, archive hash, destination and file counts.

Export the variables in the same shell that runs Harness. See [installation and hostname discovery](https://docs.adscrawl.net/guides/browser-skills).

The metadata catalog includes bilingual summaries and scoped source-file links. Browse the [English directory](https://www.adscrawl.net/integrations/browser-skills/) or [中文目录](https://www.adscrawl.net/zh/integrations/browser-skills/). Installation and lifecycle guidance is available in [Mintlify](https://docs.adscrawl.net/sdks/harness). Site knowledge remains upstream and has not been live-tested with AdsCrawl.

## Development

The session helper uses Python 3.9+ and the standard library. Run the local mock tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

These tests use fake credentials and loopback HTTP servers. They validate helper behavior; the separate [live report](docs/compatibility-0.1.16.md) records the observed browser results and their limits.

This repository has no version manifest or automatic publication workflow. Submit source changes through a PR; marketplace publication is separate. Packaging must retain `SKILL.md`, `references/`, and `scripts/` together.

## License and credits

[MIT](LICENSE). See [NOTICE](NOTICE) for upstream attribution. README images reuse the supplied official AdsCrawl main logo and the website's Harness integration icon; see [asset sources](assets/README.md).
