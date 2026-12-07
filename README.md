# AdsCrawl Harness

An Agent Skill that connects [Browser Harness](https://github.com/browser-use/browser-harness) to an AdsCrawl-hosted browser.

Use this skill for multi-step clicking, form filling, and site-specific flows. For single-page HTML, Markdown, JSON extraction, or screenshots, use [`adscrawl-browser`](https://github.com/AdsCrawl/skills) or the HTTP API instead.

The skill entry point is [`skills/SKILL.md`](skills/SKILL.md), named `adscrawl-harness`. Install or package the complete `skills/` directory so its references and Python helper remain available. See the [Remote CDP with Harness reference](skills/references/remote-cdp-with-harness.md) for the session lifecycle, export rules, and a complete example.

This is not an official Browser Use product and is not affiliated with Browser Use. The hosted browser runs on AdsCrawl, not Browser Use Cloud.

## Install the skill

| Agent | Local personal skill directory |
| --- | --- |
| Codex | `~/.agents/skills/adscrawl-harness` |
| Claude Code | `~/.claude/skills/adscrawl-harness` |
| Cursor / Grok Agents Window | `~/.agents/skills/adscrawl-harness` or `~/.cursor/skills/adscrawl-harness` |
| Grok Terminal | `~/.agents/skills/adscrawl-harness` or `~/.grok/skills/adscrawl-harness` |

Install only one copy per agent to avoid duplicate names. Keep `SKILL.md`, `references/` and `scripts/` together. The example below defaults to the shared local `~/.agents/skills` path.

Local installation does not automatically reach cloud agents. [Grok Build](https://docs.grok.com/build/agents-window/skills) requires explicit Cloud Agents sync for user skills in `~/.cursor/skills/`; it does not copy `~/.agents/skills/` automatically. [Claude Code cloud sessions](https://code.claude.com/docs/en/skills) do not read your local `~/.claude/skills/`; use the documented account or repository installation for the intended cloud session.

```bash
set -e
git clone https://github.com/AdsCrawl/adscrawl-harness.git
cd adscrawl-harness
# Codex / Grok shared local path. Choose ONE path before installing.
SKILL_PARENT="$HOME/.agents/skills"
# Claude Code: SKILL_PARENT="$HOME/.claude/skills"
# Cursor / Grok Agents Window: SKILL_PARENT="$HOME/.cursor/skills"
# Grok Terminal: SKILL_PARENT="$HOME/.grok/skills"
mkdir -p "$SKILL_PARENT"
test ! -e "$SKILL_PARENT/adscrawl-harness"
test ! -L "$SKILL_PARENT/adscrawl-harness"
ln -s "$PWD/skills" "$SKILL_PARENT/adscrawl-harness"
```

Also install the separate Browser Harness engine:

```bash
uv tool install --python 3.12 browser-harness==0.1.16
```

The engine baseline is `browser-harness==0.1.16`, reviewed from upstream source on 7 December 2026. The domain-guide snapshot is separately pinned to `83bd7548823fd9fee65463014a79c35ff338ec3d`. Neither pin is a live AdsCrawl compatibility certification. Version 0.1.16 fixes CDP URL query handling; this integration still uses official discovery and `BU_CDP_WS`.

This skill uses `BU_CDP_WS` against AdsCrawl. `browser-harness-mcp` and `browser-use --cli-mcp` are not AdsCrawl MCP (`https://api.adscrawl.net/mcp`).

## Development

The session helper uses Python 3.9+ and the standard library. Run its HTTP mock tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

Tests use fake credentials and loopback HTTP servers. They do not verify a live Browser Harness handshake, AdsCrawl billing, worker policy, or production quotas.

This repository has no version manifest or automatic publication workflow. Submit source changes through a PR; marketplace publication is a separate action. Packaging must retain `SKILL.md`, `references/`, and `scripts/` together.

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
