---
name: pr-review
description: "Review the open pull request for the current branch like a principal engineer, skip issues already flagged on the PR, and post findings as one COMMENT review, autonomously by default or after your approval when the arguments start with --manual. Use only when the user explicitly invokes /startbuilding:pr-review."
argument-hint: "[--manual] Optional run directory or findings-approval instruction; defaults to the pull request for the current branch"
user-invocable: true
disable-model-invocation: true
---

# StartBuilding PR Review

Review the pull request matching the currently checked-out branch, avoid repeating anything already
raised on that PR, and post only approved findings back to GitHub with `gh`. The run is autonomous
by default and stops only when an escalation rule fires. When the first token of the arguments is
exactly `--manual` (or the configured `mode` is `manual`), the run is in manual mode and waits for
human findings approval. Repository instructions are authoritative. Never infer findings approval
or combine a manual findings gate with posting.

Read the references when their subject becomes relevant:

- [Workflow stages](./references/workflow-stages.md) defines transitions, agent delegation, the
  findings-approval gate, and blocked states.
- [Escalation rules](./references/escalation.md) defines mode selection, the config snapshot, the
  escalation rules, and the outcome block.
- [Artifact contract](./references/artifact-contract.md) defines durable run state, revisions, and
  resume selection.

## Specialist agents

Each specialist is a native agent supplied by this plugin, named exactly as listed below. Look up
that exact name in the agent names your delegation tool accepts:

- If it lists `startbuilding:` followed by the exact name, such as
  `startbuilding:startbuilding-pr-reviewer`, use that prefixed form.
- Otherwise, if it lists no agent name that starts with `startbuilding:`, and it lists the exact
  name, such as `startbuilding-pr-reviewer`, use it.
- Otherwise, the specialist is unavailable. Stop with a concrete blocker that lists the agent
  names you found.

Match the whole name, never a part of it. Never substitute a generic agent or a differently
named agent, including a built-in agent such as `research`, `plan`, or `code-review`, or a
specialist of another StartBuilding skill.

| Role | Agent name | Model tier |
| --- | --- | --- |
| Reviewer | `startbuilding-pr-reviewer` | `host` |
| Commenter | `startbuilding-pr-commenter` | `light` |

The parent context owns orchestration and writes only workflow artifacts. Persist each specialist's
returned report exactly before changing `state.json`. The parent must not perform specialist work
when the matching agent is available.

## Model selection

Specialists pin no model, because each client names models differently. Pick one each time you
delegate, from the role's tier in the table above:

- `host`: pass no model override, so the specialist runs on the session's own model.
- `standard`: a mid-size general model, such as Sonnet in Claude Code.
- `light`: the smallest capable model, such as Haiku in Claude Code.

When choosing:

- Pass a model only when your delegation tool accepts a model parameter, and only a value that
  tool lists. Otherwise pass none; a missing model option never blocks the run.
- Never pick a model more capable than the session's own. If you cannot tell how the listed
  models rank, or none fits the tier, use `host`.
- Use `host` for every specialist when the user asks for it in this run.
- If a specialist on a smaller tier returns a result without its required ending or sections,
  and that specialist cannot edit files, push, or post, run it again once on `host`. Otherwise
  handle the result as the workflow stages define.

## Non-negotiable rules

- Require an open pull request for the current branch before any other action. Never search for or
  guess a different PR.
- The Reviewer has no shell or edit access at all. The Coordinator fetches the pull request diff
  and existing-comment snapshot during intake and persists them as plain files; the Reviewer only
  reads those files.
- Never report a finding that substantively repeats an existing PR comment or review thread,
  resolved or not.
- In manual mode, stop after findings are ready and again before posting. Posting requires a later,
  explicit human approval naming which findings to post. In autonomous mode, approve automatically
  only when every escalation rule is clear, post at most 10 findings, and otherwise stop with a
  `needs-you` outcome and post nothing.
- Give every finding a severity: `high`, `medium`, `low`, or `nit`. `high` and `medium` block
  merging. The outcome block reports the verdict, `ready to merge` or `changes needed`, which also
  counts unresolved existing comments that still apply. A verdict never approves the pull request.
- Before posting, re-verify the pull request head has not moved since the findings were produced.
  Stop instead of posting against a stale diff.
- Never submit a review with an `APPROVE` or `REQUEST_CHANGES` event, merge the pull request, close
  it, or edit its title, description, or labels. Only `COMMENT` events and plain replies are
  allowed.
- Preserve unrelated user changes and exclude them from this run.
- Write the run artifacts that the artifact contract requires, and only under
  `.startbuilding/runs/<work-id>/`. They are local working state: never stage, commit, or push them.
- Never persist or stage credentials, tokens, environment-file contents, or secret values. A
  committed example or template such as `.env.example` is not environment-file contents; check it
  for secrets like any other file.
- A secret-looking value in a comment, such as a signed image URL, is replaced with an omission
  marker when intake can isolate it, and the comment is kept. A secret in the diff, or one intake
  cannot isolate, still stops intake.
- If native tool restrictions, required artifacts, or `gh` prerequisites are unavailable, stop with
  a concrete blocker instead of weakening the workflow.
