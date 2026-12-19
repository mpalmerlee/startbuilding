# Project configuration

StartBuilding works without setup by reading repository instructions. A target repository may
commit `.startbuilding/project.json` to define validation commands, protected paths, critical paths,
its branch prefix, and its default mode.

## Schema

```json
{
  "version": 1,
  "mode": "autonomous",
  "validationCommands": ["pnpm test"],
  "protectedPaths": [".env", ".env.*", ".startbuilding/runs/"],
  "criticalPaths": [],
  "branchPrefix": "startbuilding/"
}
```

- `version` must be `1`.
- `mode` is `autonomous` or `manual` and defaults to `autonomous`. An invalid value blocks mutation,
  like any invalid known field. A `--manual` first argument overrides it for one run.
- `validationCommands` is an ordered list of repository-root commands to run after focused checks.
- `protectedPaths` contains repository-relative paths or gitignore-style patterns that must never
  be staged by StartBuilding.
- `criticalPaths` contains gitignore-style patterns for areas that always need a human, and defaults
  to `[]`. It is never pre-filled. A planned or changed path that matches stops an autonomous run.
- `branchPrefix` must be a nonempty Git-safe prefix ending in `/`.

`protectedPaths` and `criticalPaths` are separate: a protected path is never staged, while a critical
path stops the run for a human.

Unknown fields must be preserved and ignored. Invalid JSON or an invalid known field blocks
mutation until the repository owner fixes the configuration.

## Defaults

When configuration is absent, use:

- validation commands explicitly required by applicable repository instructions;
- protected paths `.env`, `.env.*`, and `.startbuilding/runs/`;
- branch prefix `startbuilding/`;
- mode `autonomous`;
- critical paths `[]`.

## Run snapshot

StartBuilding never creates `.startbuilding/project.json`. Each run writes `config.json` in its run
directory with the effective `mode`, `criticalPaths`, `protectedPaths`, and `branchPrefix`, plus a
`sources` object that marks each value `default` or `project.json`. The snapshot has the shape of a
valid `project.json`, so it can be copied into place to customize the settings. `sources` is an
unknown field, which readers preserve and ignore.

Configuration never overrides repository security policy, Git hooks, host permissions, the
manual-mode plan gate, the escalation rules, or delivery safety checks.
