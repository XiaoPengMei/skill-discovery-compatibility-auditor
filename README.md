# skill-discovery-compatibility-auditor

`skill-discovery-compatibility-auditor` is a deliberately small local CLI for one narrow job: scan a target repository for a short list of repo-scoped discovery families and explain what should load, what is blocked, and what minimal text-only fixes would improve compatibility.

It does **not** execute discovered skills or commands, emulate a runtime, mutate the target repo, or validate anything over the network.

## Supported discovery families in v1

- `.claude/commands/<name>.md`
- `.claude/skills/<name>/SKILL.md`
- `.agents/skills/<name>/SKILL.md`
- `AGENTS.md`
- `AGENTS.override.md`

## What the auditor reports

For each discovered item, the report includes:

- path
- kind
- scope
- discovery status
- effective identity/name
- notable metadata
- issues
- compatibility notes

The checks stay intentionally compact. v1 looks for common compatibility problems such as:

- Claude skills stored in the wrong shape instead of `.claude/skills/<name>/SKILL.md`
- wrong `SKILL.md` casing such as `skill.md`
- missing or weak descriptions in skill and command docs
- `.agents/skills` content that has no native `.claude/skills` projection
- nested `AGENTS.md` and `AGENTS.override.md` layering situations

## CLI surface

```bash
skill-discovery-compatibility-auditor audit /path/to/repo
skill-discovery-compatibility-auditor audit /path/to/repo --json
python -m skill_discovery_compatibility_auditor audit /path/to/repo
```

Exit codes:

- `0` — no compatibility issues were flagged
- `1` — one or more warnings/errors were flagged
- `2` — invalid invocation or unreadable target path

## Example human-readable output

```text
PASS skill discovery compatibility audit for /repo/example

Family matrix
- .claude/commands/<name>.md: total=1 loads=1 blocked=0 flagged=0
- .claude/skills/<name>/SKILL.md: total=2 loads=2 blocked=0 flagged=0
- .agents/skills/<name>/SKILL.md: total=1 loads=1 blocked=0 flagged=0
- AGENTS.md / AGENTS.override.md: total=1 loads=1 blocked=0 flagged=0

Entries
* .claude/commands/release-check.md
  kind: claude_command
  scope: repo-scoped command discovery
  discovery: loads
  identity: release-check
  notes:
    - Should load natively as a Claude command.
```

## Local install

```bash
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
```

## Fixture-driven verification

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/healthy_repo --json
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/broken_shapes
```

## Project structure

- `src/skill_discovery_compatibility_auditor/cli.py` – the single `audit` entrypoint
- `src/skill_discovery_compatibility_auditor/auditor.py` – discovery, classification, and report rendering
- `tests/test_auditor.py` – fixture-driven coverage for healthy and broken layouts
- `tests/test_cli.py` – CLI JSON/human-output coverage and exit-code checks
- `tests/fixtures/repos/` – tiny repository fixtures for supported families and failure cases
- `evidence/` – demand, scorecard, QA, and release notes

## Out of scope

- runtime execution of discovered commands or skills
- any auto-fix or rewrite engine
- networked validation
- discovery families beyond the five listed above
- frontmatter-driven skill emulation
