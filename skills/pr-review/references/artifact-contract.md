# Run artifact contract

Store transient workflow state under `.startbuilding/runs/<work-id>/`. The work ID is derived from
the pull request number, such as `pr-42-review`. If that run directory already exists, append the
next free numeric suffix, such as `pr-42-review-2`, then `-3`, and so on. Whether to ignore or
version `.startbuilding/runs/` is the repository owner's choice; do not add it to `.gitignore` or
suggest adding it.

## Files

- `request.md`: the pull request identity, URL, branch names, and head SHA at intake.
- `diff.patch`: the pull request diff fetched at intake, exactly as the Reviewer reads it.
- `existing-comments.md`: the existing-comment snapshot fetched at intake, including top-level
  review bodies, with every review thread marked `resolved` or `unresolved`, exactly as the
  Reviewer reads it.
- `findings.md`: exact initial Reviewer output, with a severity on every finding and a
  `## Verdict` section.
- `posted.md`: exact Commenter result.
- `escalation.md`: the run's copy of [escalation.md](./escalation.md), read by the Reviewer.
- `config.json`: the effective `mode` and `criticalPaths`, plus a `sources` object, in a shape that
  can be copied to `.startbuilding/project.json`.
- `decisions.md`: an append-only log of decisions made without a human, including mode changes,
  automatic approvals, and findings that were capped or dropped.
- `outcome.md`: the outcome block, including the `Rules:` and `Config:` lines.
- `state.json`: machine-readable stage, pointers, mode, approved posting scope, and posted comment
  IDs.

Never overwrite completed evidence. A repeated stage uses the next available numeric suffix, such
as `findings-2.md`, `diff-2.patch`, `existing-comments-2.md`, or `outcome-2.md`, and updates the
corresponding current pointer.

## State schema

Create state with this minimum shape and preserve unknown fields whenever it is updated:

```json
{
  "version": 1,
  "workId": "pr-42-review",
  "pullRequest": {
    "number": 42,
    "url": "https://github.com/example/example/pull/42",
    "headSha": "0000000000000000000000000000000000000000"
  },
  "stage": "intake",
  "currentDiff": null,
  "currentComments": null,
  "currentFindings": null,
  "currentOutcome": null,
  "approvedFindings": null,
  "verdict": null,
  "mode": {"value": "autonomous", "source": "default", "reason": null, "rules": []},
  "autoReReviews": 0,
  "postedCommentIds": [],
  "createdAt": "2026-01-01T00:00:00Z",
  "updatedAt": "2026-01-01T00:00:00Z"
}
```

Timestamps use UTC RFC 3339 format. Paths are repository-relative, use forward slashes, and must
not traverse outside the repository.

`verdict` is the Coordinator's verdict for the current findings artifact, `{"value": "ready to
merge" | "changes needed", "high": 0, "medium": 0, "low": 0, "nit": 0, "stillOpenBlocking": 0}`,
or `null` before one exists. The verdict check in [workflow-stages.md](./workflow-stages.md)
resets it for every persisted findings artifact and leaves it `null` when the check fails.

`currentDiff` and `currentComments` name the diff and existing-comment snapshot the Reviewer
reads: `diff.patch` and `existing-comments.md` from intake, then `diff-2.patch` and
`existing-comments-2.md` after the re-fetch for a moved head. A state without them, from a run
before 0.9.0, uses `diff.patch` and `existing-comments.md`.

`mode.source` is one of `default`, `flag`, `config`, `escalation`, `resumed`, or `legacy`;
`mode.rules` lists the rule IDs that have fired. A state with no `mode` field is a legacy run and
resumes as manual.

## Approved posting scope

A user approval must originate from explicit user language and identify which findings to post, by
number or unambiguously as all findings in the current artifact. A short affirmative reply, such as
"ok", counts when it is sent right after a `needs-you` stop whose `Recommendation` names the
findings artifact. Record the exact approved set, including any human edits to a finding's body or
location, before posting, with `"approvedBy"` (`user` or `auto`), `approvalText`, and `basis`. In
autonomous mode, the Coordinator may record `approvedBy: "auto"` with `approvalText: null` and
`basis: "escalation.md: no rule fired"`, only while every escalation rule is clear, and only for at
most 10 findings. A revised findings artifact invalidates any prior approved scope.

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
