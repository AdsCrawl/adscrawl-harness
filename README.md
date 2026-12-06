# AdsCrawl Harness

An Agent Skill that connects [Browser Harness](https://github.com/browser-use/browser-harness) to an AdsCrawl-hosted browser.

Use this skill for multi-step clicking, form filling, and site-specific flows. For single-page HTML, Markdown, JSON extraction, or screenshots, use [`adscrawl-browser`](https://github.com/AdsCrawl/skills) or the HTTP API instead.

The skill entry point is [`skills/SKILL.md`](skills/SKILL.md), named `adscrawl-harness`. Install or package the complete `skills/` directory so its references and Python helper remain available. See the [Remote CDP with Harness reference](skills/references/remote-cdp-with-harness.md) for the session lifecycle, export rules, and a complete example.

This is not an official Browser Use product and is not affiliated with Browser Use. The hosted browser runs on AdsCrawl, not Browser Use Cloud.

## Install the skill

```bash
git clone https://github.com/AdsCrawl/adscrawl-harness.git
# Link or copy the complete skills/ directory into your agent's skills path.
# Keep SKILL.md, references/, and scripts/ together.
```

Common destinations (confirm against your agent's current docs):

- Claude Code: `~/.claude/skills/adscrawl-harness` ([official skill locations](https://code.claude.com/docs/en/skills)).
- Codex: `~/.agents/skills/adscrawl-harness` (link or copy the complete `skills/` directory).

Also install a Browser Harness CLI, recommended:

```bash
uv tool install --python 3.12 browser-harness
```

The upstream README also documents `uv tool install browser-use`. This skill drives the session with `BU_CDP_WS` against AdsCrawl. Do not treat `browser-use --cli-mcp` or `browser-harness-mcp` as the same service as AdsCrawl MCP (`https://api.adscrawl.net/mcp`).

## Development

The session helper uses Python 3.9+ and the standard library. Run its HTTP mock tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

Tests use fake credentials and loopback HTTP servers. They do not verify a live Browser Harness handshake, AdsCrawl billing, worker policy, or production quotas.

This repository has no version manifest or automatic publication workflow. Submit source changes through a PR; marketplace publication is a separate action. Packaging must retain `SKILL.md`, `references/`, and `scripts/` together.

## Domain skills catalog

This repo does not vendor Browser Harness domain skill files. A metadata index is in [`catalog/domain-skills.json`](catalog/domain-skills.json), for the official AdsCrawl pages that introduce each site skill. To use a skill at runtime, copy the upstream `agent-workspace/domain-skills` directory into `$BH_AGENT_WORKSPACE/domain-skills` and set `BH_DOMAIN_SKILLS=1`.

The metadata catalog includes bilingual summaries and scoped source-file links. Browse the [English directory](https://www.adscrawl.net/integrations/browser-skills/) or [中文目录](https://www.adscrawl.net/zh/integrations/browser-skills/). Installation and lifecycle guidance is available in [Mintlify](https://docs.adscrawl.net/sdks/harness). Site knowledge remains upstream and has not been live-tested with AdsCrawl.
