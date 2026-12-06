# Domain skills catalog

This directory is a **metadata index** for the official AdsCrawl Browser Skills pages. It is not the skills themselves.

- `domain-skills.json` lists upstream [browser-harness](https://github.com/browser-use/browser-harness) domain skills (`agent-workspace/domain-skills`).
- Do not vendor the skill markdown bodies into this repository.
- Leave `summary` empty until someone has read the upstream file. Do not invent copy.
- `listOnWebsite: false` means the official site should not introduce that skill (for example `browser-use-cloud`, or checkout/payment flows).
- Runtime enablement still happens on the user's machine: copy the upstream `domain-skills` directory into `$BH_AGENT_WORKSPACE/domain-skills` and set `BH_DOMAIN_SKILLS=1`. A future `skills/scripts/sync_domain_skills.py` may automate that copy from the pinned `sourceRef`.
- When regenerating this file, pin `sourceRef` to a full upstream commit and update `checkedAt`.

The website should render an index at `/zh/integrations/browser-skills/` and one page per listed slug, such as `/zh/integrations/browser-skills/github/`. Those pages introduce what the skill is for, how to enable it, and link back to `upstreamUrl`. Do not paste upstream `scraping.md` bodies onto the marketing site.
