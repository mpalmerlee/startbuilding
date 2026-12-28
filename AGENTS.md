# StartBuilding contributor instructions

StartBuilding is a no-runtime agent plugin distributed to VS Code, GitHub Copilot CLI, and Claude
Code. Keep changes portable across all three clients.

## Source contracts

- `skills/deliver/` is the shared workflow and artifact contract.
- `skills/research/`, `skills/pr-review/`, `skills/pr-resolve/`, and `skills/repo-pr-status/` are
  independent, isolated workflow and artifact contracts. Never let one graph's Coordinator delegate
  to another graph's agents. An external orchestrator starting separate sessions is not cross-graph
  delegation.
- `agents/` contains the shared `.agent.md` definitions used by every supported client.
- Shared agent tool allowlists include both Copilot aliases and Claude-native names. Preserve each
  role's effective least-privilege boundary in both clients.
- `plugin.json`, `.plugin/plugin.json`, `.claude-plugin/plugin.json`, and
  `.claude-plugin/marketplace.json` must keep the same stable identity and release version.
- The README describes released behavior. Do not document planned behavior as available.

## Constraints

- In manual mode, preserve explicit plan approval and an explicit delivery request. In autonomous
  mode, record plan approval only when every escalation rule is clear, and deliver only as a draft
  PR or a push.
- Keep planner and reviewer roles read-only through native tool restrictions.
- Keep implementation separate from commit, push, and pull-request delivery.
- Keep `pr-review` findings approval and `pr-resolve` plan approval separate stages from any
  mutating `gh` call. Never let a mutating role submit a review `APPROVE`/`REQUEST_CHANGES` event,
  merge, close, or edit a pull request's title, description, or labels.
- Keep `repo-pr-status` read-only with respect to GitHub: no mutating `gh` call, REST `gh api` only
  with `-X GET`, and GraphQL only `query` operations.
- Do not add hooks, MCP/LSP servers, compiled extension code, or runtime services without an
  approved architecture change and cross-client security review.
- Use ASCII text, repository-relative paths, and concise comments.
- Wrap Markdown prose at 100 columns. When an edit lengthens a line, rewrap the whole paragraph
  rather than leaving one long line. Frontmatter, fenced code, table rows, and a line that is only
  one long inline code span are exempt. `./scripts/validate.sh` enforces this.
- Never commit `.startbuilding/runs/`, credentials, environment files, or generated secrets.

## Validation

After the first edit, run the narrowest relevant check. Before completion, run:

```sh
./scripts/validate.sh
claude plugin validate . --strict
```

When client behavior changes, also follow `docs/testing.md`. A release is blocked if a claimed
client does not enforce the documented role boundaries, plan gate, and delivery safeguards.
