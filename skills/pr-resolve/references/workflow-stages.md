# Workflow stages

Use only these stages:

```text
intake -> cataloging -> plan_review -> implementation
       -> implementation_blocked | delivery
       -> delivered | delivery_blocked
```

Update `state.json` only after the corresponding artifact has been written successfully.

Autonomous mode passes through `plan_review` and the stop between `implementation` and `delivery`
without stopping when every escalation rule is clear. Manual mode stops at both.
[Escalation rules](./escalation.md) defines the modes, the rules, and the outcome block.

## Start or resume

1. Read `AGENTS.md`, applicable repository instructions, optional `.startbuilding/project.json`,
   and the run selection rules in the artifact contract.
2. Run `gh auth status`. Stop with a concrete blocker if `gh` is missing or unauthenticated.
3. Run `gh pr view --json number,url,state,headRefName,baseRefName,title,body,isDraft` for the
   current branch. Stop if there is no open pull request for this branch; never search for or
   guess a different PR.
4. For a new run, derive the work ID from the pull request number, such as `pr-42-resolve`. If
   that run directory already exists, such as from a completed earlier run on the same pull
   request, append the next free numeric suffix, such as `pr-42-resolve-2`, then `-3`, and so
   on. Never reuse or overwrite an existing run directory for a new run.
5. For a new request, check whether the first token of the arguments is exactly `--manual`, and
   strip it. Read `.startbuilding/project.json` (never create it), resolve the mode, and echo
   `Mode:` and `Config:` as the first two lines. Create the run directory, then write
   `config.json` (`mode`, `criticalPaths`, `protectedPaths`), `request.md`, `escalation.md` (a
   copy of [escalation.md](./escalation.md)), and initial `state.json` with the `mode` and stage
   `intake`.
6. For a resumed request, validate the state shape and current artifact pointers before choosing a
   transition. Refresh `config.json` as the escalation rules define. A state with no `mode` field
   resumes as manual with source `legacy`.
7. Preserve unrelated working-tree changes. Report them before implementation and delivery.

## Intake

Record the pull request identity, URL, base and head branch names, and head SHA in `request.md`,
and each reviewer's latest review state.
Fetch the pull request diff (`gh pr diff` or `git diff <base>...<head>`) and every existing comment
on the pull request, including review-thread comments (resolved or not), top-level review bodies,
and plain conversation comments, and persist both as plain files (`diff.patch` and
`existing-comments.md`) in the run directory. Record each review body (`gh api graphql`,
`reviews`) with its review ID, URL, author, and state. Fetch every page of the conversation
`comments`, `reviews`, `reviewThreads`, and each thread's `comments`, by following
`pageInfo.endCursor` (at most 100 per page) until `hasNextPage` is false. Write each comment under
the omission rule in the artifact contract's "Data handling" section. A fetch failure is an
intake failure, never a partial snapshot. The Planner has no shell access and reads only what is
persisted here. Set stage `cataloging`.

## Cataloging

Invoke the native Planner with the persisted diff, the persisted existing-comment snapshot,
`request.md` (for the reviewer states), `escalation.md`, repository instructions, and nearby
tests. The Planner has no tool access beyond reading files: it
cannot edit, execute, or fetch anything itself.

The Planner assigns a stable number to each comment, review thread, or finding in a review body,
records its kind (`review-thread`, `review-body`, or `issue-comment`), root comment or review ID
or URL, file and line when it applies, author, and quoted text; assigns a category and a
recommendation (fix now, reply-only with no change, or no action needed, each with a one-line
reason) to each numbered item; and produces one implementation plan covering only the items
recommended "fix now", mapping every planned change back to the comment numbers it addresses.
The plan puts every change in one commit group by default, and uses more groups only when no path
appears in two of them. Each group lists its paths.

Persist the exact result to the next plan artifact, set `currentPlan`, clear `planApproval`, and
set stage `plan_review`.

- In manual mode, stop. Tell the user the artifact path and ask for approval or revisions. Never
  implement in the turn that creates or revises the plan.
- In autonomous mode, evaluate the plan's `## Escalation` section and match `criticalPaths`
  against the group paths, intersect `git status` paths with the plan's paths (rule 7), and check
  P3 by joining the `request.md` review states with each catalog entry's author and recommendation.
  If all are clear, record an automatic approval as the artifact contract
  defines, append it to `decisions.md`, and continue in the same turn. Otherwise write a
  `needs-you` outcome, set `mode` to manual with source `escalation` and the fired `rules`, and
  stop at `plan_review`. The `Recommendation` says which way the run will go once the user answers.

## Plan approval and branch check

In manual mode, continue only after explicit user approval of `currentPlan`. Record that approval
as defined by the artifact contract and require `planApproval.artifact` to equal `currentPlan`
before implementation. An autonomous run continues on its automatic approval, under the same
requirement.

Answering a `plan_review` stop follows the return rule in the escalation rules. When the run
resumes as autonomous, implementation goes straight to delivery in the same turn.

Confirm the current branch is still the pull request's head branch and is not the repository's
default branch. Set stage `implementation` only after these checks pass.

If the user requests plan changes, invoke the Planner again, persist a suffixed plan, clear prior
approval, and return to `plan_review`. Manual mode stops there; autonomous mode evaluates the
revised plan as described under Cataloging.

## Implementation

Before invoking the Implementer, record the current `git status` paths (minus
`.startbuilding/runs/`) in `state.json` as `preexistingPaths`.

Invoke the native Implementer with the approved plan, run path, existing-change summary, and
validation policy. After its first substantive edit, the Implementer runs the narrowest relevant
check, then only commands explicitly configured in `.startbuilding/project.json` or required by
applicable repository instructions.

Persist its exact report to the next implementation artifact and set `currentImplementation`. The
Implementer never commits, pushes, or replies to pull request comments.

Set stage `delivery` only when the report's last line is exactly `Status: ready for delivery`. If it
ends `Status: blocked`, set stage `implementation_blocked` and stop. Treat any other ending,
including a missing status line, as a malformed report: set stage `implementation_blocked`, tell
the user the report was malformed, and stop.

In manual mode, stop after setting stage `delivery`, and deliver only in a later turn. In autonomous
mode, before the Committer runs, compute the changed paths: the `git status` paths minus
`.startbuilding/runs/` and minus `preexistingPaths`. Write a `needs-you` outcome and stop at
`delivery` when any of these is true; this is a non-plan stop, so the run stays manual:

- the changed paths are not a subset of the plan's group paths, or do not equal the report's
  `## Changed paths` (P5);
- `criticalPaths` matches a changed path (rule 2);
- the report's `## Escalation` marks rule 2, 3, 4, or 9 as fired;
- the report's `## Validation` or `## Unresolved issues` shows a red check (rule 8).

A rule the user already answered at `plan_review` does not count here when `planApproval.approvedBy`
is `user`, unless the Implementer's `## Escalation` evidence for that rule describes a change the
approved plan did not contain. P5 still stops the run when a changed path falls outside the plan.

Otherwise invoke the Committer in the same turn.

## Delivery

Invoke the native Committer with the approved plan, the implementation report, the full comment
catalog, and the comment numbers already recorded in `repliedCommentNumbers`. The Committer
requires an empty index, makes one commit per planned group (usually one; groups that share a
path are committed together), pushes once after all commits land, and replies to each
catalogued comment: no reply for "no action needed" items, a reply naming the commit that
addressed a "fix now" item, or a reply carrying the plan's recorded reasoning for a "reply-only,
no change" decision. Review-thread comments get a threaded reply; plain conversation comments get
a new comment that references the original. A `review-body` item gets a new conversation comment
that links the review URL and quotes the finding.

Persist the exact result to `delivery.md` (or the next suffixed `delivery-2.md` on a repeated
attempt). The Committer never edits workflow artifacts: the Coordinator adds every comment number
in the result's `## Replies` section to `repliedCommentNumbers`, whether delivery finished or
stopped partway, then sets stage `delivered` or `delivery_blocked`. In autonomous mode, also write
`outcome.md`, where `delivered` means the replies were posted.
