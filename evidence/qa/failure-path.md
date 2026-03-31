# Failure Path QA

## Commands exercised

```bash
python3 -m unittest discover -s tests
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/broken_shapes
.venv/bin/skill-discovery-compatibility-auditor audit tests/fixtures/repos/layered_agents --json
```

## Expected result

- the broken-shapes fixture should flag wrong Claude skill shape, wrong `SKILL.md` casing, a weak command description, and a missing native Claude projection for the portable skill
- the layered-AGENTS fixture should show that the files still load, but nested layering should be flagged clearly
- both commands should exit `1`

## Actual result

- the broken fixture produced a failing human-readable report with `wrong_file_shape`, `wrong_skill_casing`, `weak_description`, and `missing_claude_projection`
- the layered AGENTS fixture produced `ok: false` JSON output while still marking each instruction file as `loads`, with `flagged: 2` for the AGENTS family
- no discovered command or skill was executed during auditing
