# Release Evidence

## Release command set

```bash
python3 -m unittest discover -s tests
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install --no-build-isolation -e .
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/healthy_repo --json
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/broken_shapes
```

## What shipped

- a small Python CLI with exactly one command surface: `audit <target> [--json]`
- support for only the requested discovery families in v1: Claude commands, Claude skills, portable agent skills, and AGENTS-style instruction files
- a compact report model with path, kind, scope, discovery status, effective identity, notable metadata, issues, and compatibility notes
- fixture-driven tests for healthy layouts, Claude skill shape failures, weak descriptions, missing native projection, and nested AGENTS layering
- README plus demand, scorecard, QA, and release evidence files

## Scope check

- no runtime execution of discovered skills or commands
- no runtime emulator
- no auto-fix engine
- no networked validator
- no widening beyond the listed discovery families

## Public demo statement

This release proves one narrow workflow: a developer can point a local repo at a compact auditor and get a human-readable or JSON explanation of what will load for each supported discovery family, what compatibility issues exist, and what minimal text-only fixes would reduce ambiguity.
