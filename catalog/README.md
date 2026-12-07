# Domain skills catalog

This is the metadata source for the AdsCrawl [English](https://www.adscrawl.net/integrations/browser-skills/) and [Chinese](https://www.adscrawl.net/zh/integrations/browser-skills/) Browser Skills directories. It does not contain upstream guide bodies.

`domain-skills.json` records the pinned Browser Harness source commit, all 195 upstream directories and their files. The bilingual editorial review on 6 December 2026 lists 183 entries. This review describes the source; it does not verify live AdsCrawl compatibility. The source inventory and host evidence were checked again on 7 December 2026; summaries retain their separate review date.

## Fields

- `summary` and `summaryZh`: concise English and Chinese summaries grounded in the pinned guide.
- `category`: the website filter category.
- `approach`: `api` (API or HTTP first), `browser`, `mixed`, or `exclude`. This is guidance from the source, not a promise that an endpoint is public or unchanged.
- `files`: all source filenames; `listedFiles`: the subset covered by the website introduction.
- `upstreamUrl`: source directory at the pinned commit.
- `listOnWebsite`: whether to generate a directory card and localized detail pages.
- `flags`: source and review notes, including unverified AdsCrawl compatibility.
- `hosts`: exact webpage or API hosts found in the scoped source files, never inferred from the slug.
- `hostSources`: the supporting listed file for each host; retain this evidence in the full catalog.
- `hostNotes` and `hostNotesZh`: alias, tenant-pattern or missing-host limitations. Host metadata does not configure runtime matching.
- `hostsReviewedAt`: host-evidence review date, independent of `summaryReviewedAt`.

Checkout/payment, Browser Use Cloud, empty directories and dedicated email composition/warmup guides are excluded. Mixed folders may have a narrower `listedFiles` scope. A full runtime copy still includes other upstream files and does not authorize executing their workflows.

## Updating the catalog

1. Compare the pinned SHA with a specific upstream head SHA. Inspect the changed file list before editing summaries. If `agent-workspace/domain-skills/` is unchanged, keep the pin or advance it after review; do not rewrite summaries just because engine files changed.
2. For changed guides, inspect their bodies and decide whether each change affects a listed file or an excluded workflow. Update the inventory, `listedFiles`, `listOnWebsite`, bilingual summaries and host evidence only where needed. Never infer hosts from slugs or turn excluded flows into advertised features.
3. Keep `sourceRef`, every `upstreamUrl`, inventory counts and `checkedAt` consistent. Update `summaryReviewedAt` only for a summary review and `hostsReviewedAt` for host evidence. Retain explicit unverified flags.
4. If the source pin changes, update the bundled `skills/references/domain-skills-source.json` and its archive SHA-256. This small manifest must remain inside the installed skill so copying only `skills/` still works. Keep the engine version review separate from the domain-guide pin.
5. Run `python3 -m unittest discover -s tests -v`. The tests use local fixtures and mock HTTP only. Validate a downloaded pinned archive with the sync helper in a temporary workspace, then remove that task-owned workspace. Do not run a paid browser session as part of a catalog refresh.
6. In the website checkout, run `node scripts/sync-browser-skills.mjs /absolute/path/to/adscrawl-harness/catalog/domain-skills.json`, then the same command with `--check`. This updates the full metadata and compact client catalog together. Check search by host, aliases and both localized detail pages.
7. Sync the README, complete skill, website installation examples and Mintlify English/Chinese guides. Refresh the website documentation export from the published Mintlify source after release. Keep unrelated editor drafts out of the release.

## Recorded upstream review

On 7 December 2026, the reviewed upstream head was `7080b112d508459236a4124d874637f980b44ba3`, 48 commits ahead of the retained domain-guide pin `83bd7548823fd9fee65463014a79c35ff338ec3d`. The only changed domain-guide file was `browser-use-cloud/cloud.md`, which this catalog excludes. The 183 listed entries therefore retain their reviewed summaries. This statement is about those two immutable commits, not a claim that future upstream main is unchanged.

[Compare the reviewed commits](https://github.com/browser-use/browser-harness/compare/83bd7548823fd9fee65463014a79c35ff338ec3d...7080b112d508459236a4124d874637f980b44ba3). Engine 0.1.16 includes CDP query preservation changes; source review does not prove AdsCrawl handshake, tab creation or file transfer compatibility.

## Runtime installation

Install the complete AdsCrawl Harness skill and run its `scripts/sync_domain_skills.py` helper. It downloads the pinned upstream archive, verifies the SHA-256 and installs only the guides, the upstream MIT license and a source receipt into `$BH_AGENT_WORKSPACE/domain-skills`. Set `BH_DOMAIN_SKILLS=1` in the shell that runs Harness. The default workspace is `~/.config/adscrawl-harness/domain-workspace`.

The CLI package and `browser-use skill install` do not include these files. The full runtime copy can include upstream workflows excluded from this metadata catalog; installation does not authorize running them. See the [installation guide](https://docs.adscrawl.net/guides/browser-skills) and the bundled [sync reference](../skills/references/domain-skills-installation.md).

Source: Browser Use / Browser Harness, MIT, Copyright 2026 Browser Use. AdsCrawl maintains its integration and directory independently, without affiliation or endorsement.
