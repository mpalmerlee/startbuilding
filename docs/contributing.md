# Contributing

## Prerequisites

- Git
- Python 3 for static validation
- VS Code with GitHub Copilot, GitHub Copilot CLI, and Claude Code for full acceptance testing
- GitHub CLI for the end-to-end delivery test

The plugin itself has no Python or Node.js runtime dependency.

## Make a change

1. Read `AGENTS.md` and the relevant contract under `skills/deliver/`, `skills/research/`,
   `skills/pr-review/`, `skills/pr-resolve/`, or `skills/repo-pr-status/`.
2. Keep the shared skill host-neutral.
3. When changing a specialist, update both native agent files and preserve equivalent behavior.
4. Agent `## Practices` sections are guidelines copied by hand, and no validator checks them.
   Every agent has the write-plainly bullet. Other bullets are shared within these groups:
   - Planners: `planner`, `pr-resolve-planner`.
   - Implementers: `implementer`, `pr-resolve-implementer`.
   - Reviewers: `reviewer`, `pr-reviewer`. Each words its complexity bullet for its own verdict
     scale.
   - Coordinators that run checks: `coordinator` (deliver), `pr-resolve-coordinator`.
   - Orchestration-only coordinators: `pr-review-coordinator`, `repo-pr-status-coordinator`,
     `research-coordinator`. They cite artifacts or command output instead of running checks.

   When you change a bullet, update the other agents in its group. Never copy one coordinator
   group's wording into the other.
5. Keep frontmatter restricted to fields supported by that client.
6. Update the README and changelog when released behavior changes.
7. Run focused validation after the first edit and the complete checks before requesting review.

## Validate

Run the repository validator:

```sh
./scripts/validate.sh
```

When Claude Code is installed, also run its native schema validator:

```sh
claude plugin validate . --strict
```

Follow `docs/testing.md` for changes to workflow transitions, permissions, approval behavior,
installation, or delivery safety.

## Release changes

For every release:

1. Choose the semantic version.
2. Update `plugin.json`, `.plugin/plugin.json`, `.claude-plugin/plugin.json`, and
   `.claude-plugin/marketplace.json` together.
3. Add a dated changelog entry.
4. Run static and cross-client acceptance checks from a clean worktree.
5. Test installation from the public Git repository with a clean client profile.
6. Tag the exact accepted commit with `v<version>`.

Do not publish a version that bypasses the manual-mode gates, the autonomous-mode escalation rules,
or delivery safety, or advertises a client whose native role restrictions were not verified.
