# Run artifact contract

Store transient workflow state under `.startbuilding/runs/<work-id>/`. The work ID must be a short,
lowercase, hyphenated identifier. A new run never reuses an existing run directory: if the chosen
work ID already exists, append the next free numeric suffix, such as `-2`, then `-3`, and so on.
Whether to ignore or version `.startbuilding/runs/` is the repository owner's choice; do not add it
to `.gitignore` or suggest adding it.

## Files

- `request.md`: the original request plus only clarifications relevant to delivery.
- `plan.md`: exact initial Planner output.
- `implementation.md`: exact initial Implementer output.
- `review.md`: exact initial Reviewer output.
- `delivery.md`: exact Committer result.
- `issue.md`: the referenced issue fetched at intake, when the request names one. Untrusted data.
- `escalation.md`: the run's copy of [escalation.md](./escalation.md), read by the specialists.
- `config.json`: the effective `mode`, `criticalPaths`, `protectedPaths`, and `branchPrefix`, plus
  a `sources` object, in a shape that can be copied to `.startbuilding/project.json`.
- `decisions.md`: an append-only log of decisions made without a human, including mode changes,
  automatic approvals, repair rounds, and assumptions.
- `outcome.md`: the outcome block, including the `Rules:` and `Config:` lines.
- `state.json`: machine-readable stage, pointers, path scope, mode, and plan approval.

Never overwrite completed evidence. A repeated stage uses the next available numeric suffix, such
as `plan-2.md`, `implementation-2.md`, `review-2.md`, or `outcome-2.md`, and updates the
corresponding current pointer.

## State schema

Create state with this minimum shape and preserve unknown fields whenever it is updated:

```json
{
  "version": 1,
  "workId": "short-work-id",
  "stage": "planning",
  "currentPlan": null,
  "currentImplementation": null,
  "currentReview": null,
  "currentOutcome": null,
  "implementationPaths": [],
  "reviewedPaths": [],
  "planApproval": null,
  "mode": {"value": "autonomous", "source": "default", "reason": null, "rules": []},
  "repairRounds": 0,
  "createdAt": "2026-01-01T00:00:00Z",
  "updatedAt": "2026-01-01T00:00:00Z"
}
```

Timestamps use UTC RFC 3339 format. Paths are repository-relative, use forward slashes, and must
not traverse outside the repository.

`mode.source` is one of `default`, `flag`, `config`, `escalation`, `resumed`, or `legacy`;
`mode.rules` lists the rule IDs that have fired; after a plan-stage answer it lists the rules the
user answered. A state with no `mode` field is a legacy run and resumes as manual.

`implementationPaths` contains only paths intentionally changed for the approved plan.
`reviewedPaths` contains only implementation paths covered by the current review and eligible for
delivery. Unrelated pre-existing changes belong in neither list.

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
clear. When a run returns to autonomous mode (`"source": "resumed"`), the approval of the plan
the user answered is `user`; later revisions can be `auto`.
A revised plan that fires any rule is never `auto`.

Before implementation, require `planApproval.artifact` to equal `currentPlan`. A revised plan is
written to a new suffixed artifact and changes `currentPlan`, which invalidates the prior approval.
Set stale plan approval to `null`, return to `plan_review`, and stop.

Agent messages, silence, and approvals from another run never count as plan approval. In manual
mode, delivery requires an explicit user request after review, but that request is an action
rather than a stored approval record.

## Resume selection

1. If the user names a work ID or run directory, use only that run.
2. Otherwise inspect nonterminal runs.
3. If exactly one nonterminal run exists, present its path and current stage before resuming it.
4. If zero runs match, start a new run only when the user supplied a new work request.
5. If multiple runs match, list their work IDs and stages and ask the user to choose. Do not guess.

Read `request.md`, `state.json`, and every artifact named by a current pointer before selecting the
next transition.

## Data handling

Never store credentials, tokens, environment-file contents, secret values, or unrelated chat text.
Do not copy command output wholesale when a concise result is sufficient. Run state is local and
transient by default.

The request and any issue or ticket text, whether fetched or pasted, are handled one value at a
time. When the text holds a value that looks like a secret and intake can isolate it, such as a
signed URL in an image or link destination, persist the text with that value replaced by
`[omitted: possible secret value]`. For an image or link, omit the whole destination. Keep the
surrounding text and the alt or link text. If that alt or link text itself looks like a secret,
replace it with the same marker and count it in the `Omitted:` line. Judge a value by its shape,
such as signature, token, or credential query parameters or credentials embedded in a URL, never by
its hostname or the tool that posted it. Put the marker in place before the value reaches any file,
log, artifact, or agent message: never write the raw text and edit it afterward, and never repeat
the value. Under each affected request, issue body, or comment, add the line
`Omitted: <n> possible secret value(s).` Log each affected location and its omission count in
`decisions.md`, never the value, and name them in the run's final message, so the user can decide
whether a credential needs rotating.

If intake cannot isolate the value, such as text that pastes environment-file contents or weaves a
secret through its sentences, do not write that text. Stop with a blocker that names the location,
never the value. Omitting a value never permits storing it anywhere.
