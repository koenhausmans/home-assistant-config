# AGENTS.md

Home Assistant config: automation blueprints, dashboards, helpers and Bubble Card modules (YAML + README). No build, tests or CI. `scripts/ha_install.py` deploys everything through the HA API.

## Invariants

Before editing `blueprints/<group>/<name>.yaml`, read `docs/invariants/<name>.md`. Each rule fixes a real bug; "simplifying" one brings it back.

## Validating

Standard YAML linters reject the `!input` tag. Check structure for each touched blueprint:

```bash
python3 -c "import yaml,sys; yaml.SafeLoader.add_multi_constructor('!', lambda l,s,n: None); yaml.load(open(sys.argv[1]), Loader=yaml.SafeLoader); print('ok')" <file>
```

## Templating

- `!input` can't be used inside Jinja: capture it in `variables:` (or `trigger_variables:` for trigger templates).
- Templated `variables:` reference only `!input` variables, never other templated ones (evaluation order).

## Conventions

- Group blueprints by purpose under `blueprints/`.
- File paths are stable: HA keys imports by `source_url`, so a rename creates a duplicate.
- Install via native blueprint import (README badges). HACS has no blueprint category — no `hacs.json`.
- Keep `README.md` input descriptions in sync with each `input:` block.
- Release with `vMAJOR.MINOR.PATCH` tags per user-facing change; no version in YAML.
- You may commit on the current branch once the work is complete and all applicable checks have passed on the final changes.

## Deploying

- After each successful commit, immediately deploy its Home Assistant changes with `scripts/ha_install.py <target> <files>` unless the user asks to defer deployment. Skip commits with no deployable changes.
- Deploy only the committed changes. Preserve unrelated live configuration; if you cannot isolate the changes or deployment fails, report the blocker.
- Push to Git only on explicit request.
