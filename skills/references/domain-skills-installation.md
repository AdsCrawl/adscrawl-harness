# Install optional domain guides

The helper downloads only the pinned GitHub source archive, verifies the bundled SHA-256, and installs the domain guides with `browser-harness-LICENSE` and `.adscrawl-source.json` inside `domain-skills`. It does not call AdsCrawl or start a billable browser. The default workspace matches the example below; set `BH_AGENT_WORKSPACE` if you use another directory.

Run from the cloned repository root. If you copied the skill instead, replace `skills/scripts/sync_domain_skills.py` with the installed skill's `scripts/sync_domain_skills.py` path. Its source manifest is bundled in `references/`, so the full Git checkout is not required.

```bash
set -e
# Run from this installed skill directory.
export BH_AGENT_WORKSPACE="$HOME/.config/adscrawl-harness/domain-workspace"
python3 scripts/sync_domain_skills.py
export BH_DOMAIN_SKILLS=1
```

An existing nonempty destination is left unchanged unless you add `--force` after reviewing its contents. The helper validates the new files before replacement and restores the old directory if replacement fails. If rollback itself fails, the error gives the preserved backup path. `--dest` must point to a directory named `domain-skills` without symlink parents. It never edits your shell startup files.

For an offline installation, add `--archive /path/to/reviewed-source.zip`; the same validation applies. To deliberately choose a different reviewed source, pass a full commit SHA with `--ref`. This overrides the bundled pin and may differ from the website catalog. Successful output reports the commit, archive hash, destination and file counts.

Keep the exports in the same shell that runs Harness. Stop only the named daemon owned by your task before reconnecting with a changed environment. A daemon stop is not AdsCrawl session cleanup.

The website catalog is metadata only. Its listed hosts do not change runtime hostname matching. Tenant domains, aliases and topic folders may require an explicit folder instruction. Installing all guides does not authorize executing excluded workflows.
