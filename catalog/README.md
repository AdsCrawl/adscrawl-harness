# Domain skills catalog

This is the metadata source for the AdsCrawl [English](https://www.adscrawl.net/integrations/browser-skills/) and [Chinese](https://www.adscrawl.net/zh/integrations/browser-skills/) Browser Skills directories. It does not contain upstream guide bodies.

`domain-skills.json` records the pinned Browser Harness source commit, all 195 upstream directories and their files. The bilingual editorial review on 6 December 2026 lists 183 entries. This review describes the source; it does not verify live AdsCrawl compatibility.

## Fields

- `summary` and `summaryZh`: concise English and Chinese summaries grounded in the pinned guide.
- `category`: the website filter category.
- `approach`: `api` (API or HTTP first), `browser`, `mixed`, or `exclude`. This is guidance from the source, not a promise that an endpoint is public or unchanged.
- `files`: all source filenames; `listedFiles`: the subset covered by the website introduction.
- `upstreamUrl`: source directory at the pinned commit.
- `listOnWebsite`: whether to generate a directory card and localized detail pages.
- `flags`: source and review notes, including unverified AdsCrawl compatibility.

Checkout/payment, Browser Use Cloud, empty directories and dedicated email composition/warmup guides are excluded. Mixed folders may have a narrower `listedFiles` scope. A full runtime copy still includes other upstream files and does not authorize executing their workflows.

## Updating the catalog

1. Select a full upstream commit and inspect its `agent-workspace/domain-skills` tree.
2. Read the relevant guide content before editing either summary. Check API-first advice, aliases and the advertised workflow scope.
3. Keep the original file inventory, set `listedFiles`, and update `sourceRef`, inventory `checkedAt`, `summaryReviewedAt` and counts as appropriate. Do not silently fall back to an older snapshot.
4. Run `python3 -m unittest discover -s tests -v`, then submit a focused PR.
5. In the website checkout, run `node scripts/sync-browser-skills.mjs /absolute/path/to/adscrawl-harness/catalog/domain-skills.json`. Use `--check` to verify parity. The site generates both locales from this metadata.

Runtime installation is separate: copy the upstream directory into `$BH_AGENT_WORKSPACE/domain-skills`, preserve its MIT license, and set `BH_DOMAIN_SKILLS=1`. The CLI package and `browser-use skill install` do not include these files. See the [installation guide](https://docs.adscrawl.net/guides/browser-skills).

Source: Browser Use / Browser Harness, MIT, Copyright 2026 Browser Use. AdsCrawl maintains its integration and directory independently, without affiliation or endorsement.
