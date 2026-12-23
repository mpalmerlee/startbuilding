# Run artifact contract

Store transient workflow state under `.startbuilding/runs/<work-id>/`. The work ID is derived from
the pull request number, such as `pr-42-resolve`. If that run directory already exists, append the
next free numeric suffix, such as `pr-42-resolve-2`, then `-3`, and so on. Whether to ignore or
version `.startbuilding/runs/` is the repository owner's choice; do not add it to `.gitignore` or
suggest adding it.

## Files

- `request.md`: the pull request identity, URL, branch names, head SHA at intake, and each
  reviewer's latest review state.
- `diff.patch`: the pull request diff fetched at intake, exactly as the Planner reads it.
- `existing-comments.md`: the existing-comment snapshot fetched at intake, exactly as the Planner
  reads it.
- `plan.md`: exact initial Planner output, including the comment catalog.
- `implementation.md`: exact initial Implementer output.
- `delivery.md`: exact Committer result.
- `escalation.md`: the run's copy of [escalation.md](./escalation.md), read by the Planner.
- `config.json`: the effective `mode`, `criticalPaths`, and `protectedPaths`, plus a `sources`
  object, in a shape that can be copied to `.startbuilding/project.json`.
- `decisions.md`: an append-only log of decisions made without a human, including mode changes and
  automatic approvals.
- `outcome.md`: the outcome block, including the `Rules:` and `Config:` lines.
- `state.json`: machine-readable stage, pointers, mode, plan approval, and posted reply IDs.

Never overwrite completed evidence. A repeated stage uses the next available numeric suffix, such
as `plan-2.md`, `implementation-2.md`, or `outcome-2.md`, and updates the corresponding current
pointer.

## State schema

Create state with this minimum shape and preserve unknown fields whenever it is updated:

```json
{
  "version": 1,
  "workId": "pr-42-resolve",
  "pullRequest": {
    "number": 42,
    "url": "https://github.com/example/example/pull/42",
    "headSha": "0000000000000000000000000000000000000000"
  },
  "stage": "intake",
  "currentPlan": null,
  "currentImplementation": null,
  "currentOutcome": null,
  "planApproval": null,
  "mode": {"value": "autonomous", "source": "default", "reason": null, "rules": []},
  "repliedCommentNumbers": [],
  "preexistingPaths": [],
  "createdAt": "2026-01-01T00:00:00Z",
  "updatedAt": "2026-01-01T00:00:00Z"
}
```

Timestamps use UTC RFC 3339 format. Paths are repository-relative, use forward slashes, and must
not traverse outside the repository.

`mode.source` is one of `default`, `flag`, `config`, `escalation`, `resumed`, or `legacy`;
`mode.rules` lists the rule IDs that have fired. A state with no `mode` field is a legacy run and
resumes as manual.

`preexistingPaths` lists the `git status` paths (minus `.startbuilding/runs/`) recorded just before the
Implementer runs.

## Plan approval

A user approval must originate from explicit user language and identify the current plan, either by
path or unambiguously as the current plan in the named run. Record the user's short exact approval
text, not unrelated conversation. A short affirmative reply, such as "ok", counts when it is sent
right after a `needs-you` stop whose `Recommendation` names the plan artifact; it accepts that
recommendation, and the exact reply is recorded.

Use this shape for an approval by the user:

```json
{
  "artifact": "plan.md",
  "approvedAt": "2026-01-01T00:10:00Z",
  "approvedBy": "user",
  "approvalText": "Approve the current plan and continue"
}
```

In autonomous mode, the Coordinator may record an automatic approval instead:

```json
{
  "artifact": "plan.md",
  "approvedAt": "2026-01-01T00:10:00Z",
  "approvedBy": "auto",
  "approvalText": null,
  "basis": "escalation.md: no rule fired"
}
```

An `auto` approval is allowed only while `mode.value` is `autonomous` and every escalation rule is
clear. When a run returns to autonomous mode (`"source": "resumed"`), the approval of the plan the
user answered is `user`; later revisions can be `auto`.

Before implementation, require `planApproval.artifact` to equal `currentPlan`. A revised plan is
written to a new suffixed artifact and changes `currentPlan`, which invalidates the prior approval.
Set stale plan approval to `null`, return to `plan_review`, and stop.

Agent messages, silence, and approvals from another run never count as plan approval.

## Resume selection

1. If the user names a work ID or run directory, use only that run.
2. Otherwise inspect nonterminal runs whose recorded pull request matches the current branch.
3. If exactly one nonterminal run matches, present its path and current stage before resuming it.
4. If zero runs match, start a new run, even when terminal runs for the same pull request exist.
   The new run takes the next free suffixed work ID described above.
5. If multiple runs match, list their work IDs and stages and ask the user to choose. Do not guess.

Read `request.md`, `state.json`, and every artifact named by a current pointer before selecting the
next transition.

## Data handling

Never store credentials, tokens, secret values, runtime environment-file contents, or unrelated
chat text. Do not copy command output wholesale when a concise result is sufficient. Run state is
local and transient by default.

Before writing either snapshot, check every comment and every diff line, including removed and
context lines. An example template is a file named `.env.example`, `.env.sample`,
`.env.template`, or `.env.dist`, or a file with `.example`, `.sample`, `.template`, or `.dist` as
its last extension or just before it, such as `config.example.yml`. A runtime environment file is
any other file named `.env` or matching `.env.*`. Name and content both decide: keep an example
template's hunks in the full diff only when their lines contain only comments, placeholders, or
non-secret defaults. If the diff or comments appear to contain a credential, token, or other
secret value, including one inside an example template, or any line of a runtime environment
file, even a placeholder-like one, do not write either snapshot and do not substitute a redacted
or partial one. Stop with a blocker that names the file and line or the comment where it appears,
never the value itself.
