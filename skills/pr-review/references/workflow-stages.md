# Workflow stages

Use only these stages:

```text
intake -> reviewing -> findings_review -> posting -> posted | posting_blocked
                                        -> reviewing (revise findings)
```

Update `state.json` only after the corresponding artifact has been written successfully.

Autonomous mode passes through `findings_review` without stopping when every escalation rule is
clear. Manual mode stops there. [Escalation rules](./escalation.md) defines the modes, the rules,
and the outcome block.

## Start or resume

1. Read `AGENTS.md`, applicable repository instructions, optional `.startbuilding/project.json`
   (never create it), and the run selection rules in the artifact contract.
2. Run `gh auth status`. Stop with a concrete blocker if `gh` is missing or unauthenticated.
3. Run `gh pr view --json number,url,state,headRefName,baseRefName,title,body,isDraft` for the
   current branch. Stop if there is no open pull request for this branch; never search for or
   guess a different PR.
4. For a new run, derive the work ID from the pull request number, such as `pr-42-review`. If
   that run directory already exists, such as from a completed earlier run on the same pull
   request, append the next free numeric suffix, such as `pr-42-review-2`, then `-3`, and so
   on. Never reuse or overwrite an existing run directory for a new run.
5. For a new request, check whether the first token of the arguments is exactly `--manual`, and
   strip it. Resolve the mode, and echo `Mode:` and `Config:` as the first two lines. Create the
   run directory, then write `config.json` (`mode`, `criticalPaths`), `request.md`,
   `escalation.md` (a copy of [escalation.md](./escalation.md)), and initial `state.json` with
   the `mode` and stage `intake`.
6. For a resumed request, validate the state shape and current artifact pointers before choosing a
   transition. Refresh `config.json` as the escalation rules define. A state with no `mode` field
   resumes as manual with source `legacy`.
7. Preserve unrelated working-tree changes. Report them before continuing the run.

## Intake

Record the pull request identity, URL, base and head branch names, head SHA, and repository
visibility in `request.md`. Get the visibility with `gh repo view --json visibility` and record it
as `Visibility:`.
Fetch the pull request diff (`gh pr diff` or `git diff <base>...<head>`) and every existing comment
on the pull request, including review-thread comments (resolved or not), top-level review bodies,
and plain conversation comments, and persist both as plain files (`diff.patch` and
`existing-comments.md`) in the run directory. Mark each review thread in `existing-comments.md` as
`resolved` or `unresolved`, from its `isResolved` field (`gh api graphql`, `reviewThreads`), so the
Reviewer can tell which concerns are still open. Record each review body (`reviews`) with its
review ID, author, and state. Fetch every page of conversation `comments`, `reviews`,
`reviewThreads`, and each thread's `comments`, by following `pageInfo.endCursor` (at most 100 per
page) until `hasNextPage` is false, before marking any thread. Write each comment under the
omission rule in the artifact contract's "Data handling" section.
A fetch failure is an intake failure, never a partial snapshot. The Reviewer has no shell access and
reads only what is persisted here. Set `currentDiff` and `currentComments` to them. Set stage
`reviewing`.

## Verdict check

Run this after every persisted findings artifact: the first one, a revision the user requested,
and the re-review after a moved head. Each artifact gets its own verdict.

1. Set `state.json` `verdict` to `null` first, so a stale verdict never survives.
2. Every finding and every still-open comment must carry one of the four severities, and the
   `## Verdict` section must be present. If either is missing, invoke the Reviewer once more and
   persist a suffixed findings artifact, and set `currentFindings` to it.
3. Count the `high`, `medium`, `low`, and `nit` findings and the still-open `high` or `medium`
   comments yourself. The verdict is `ready to merge` when both blocking counts are zero, and
   `changes needed` otherwise. Record it in `state.json` `verdict`. When it differs from the
   Reviewer's `Verdict:` line, use your own and log the difference in `decisions.md`. The counts
   cover the whole findings artifact with the Reviewer's severities, including findings that the
   10-finding cap or a manual approval leaves unposted or relabels.
4. If the second artifact still fails step 2, leave `verdict` `null` and set the stage to
   `reviewing`, from whichever stage the check ran in, so a resume invokes the Reviewer again on
   `currentDiff` and `currentComments`. A resumed run starts the check over: the Reviewing
   invocation plus one retry, before the next stop. In autonomous mode, write a `blocked` outcome
   and stop. In manual mode, stop and report the blocker and the artifact path to the user, without
   writing `outcome.md`.

## Reviewing

Invoke the native Reviewer with the diff at `currentDiff`, the pull request description, repository
instructions, and the snapshot at `currentComments`. The Reviewer has no tool access beyond
reading files: it cannot edit, execute, or fetch anything itself. It must read every existing
comment before drafting findings and drop any finding that substantively repeats one.

Persist the exact result to the next findings artifact, set `currentFindings`, run the
[verdict check](#verdict-check), then set stage `findings_review`.

- In manual mode, stop. Tell the user the artifact path and ask which findings to post.
- In autonomous mode, evaluate the Reviewer's `## Escalation` section and rule `R1`. If any rule
  fired, post nothing, write a `needs-you` outcome, set `mode` to manual with source `escalation`
  and the fired `rules`, and stop at `findings_review`. The run then stays manual: the user's
  answer is the findings approval. Otherwise approve the top 10 findings by severity, `high`
  first, with `approvedBy: "auto"`, log the cap and any dropped findings in `decisions.md`, set
  stage `posting`, and continue in the same turn. If the findings artifact reports
  `No findings.`, the approved scope is empty and the Commenter posts the no-findings review
  described under Posting.

## Findings review

In manual mode, continue only after an explicit human response identifying which findings to post,
with any edits.

- If the human requests revised findings, invoke the Reviewer again, persist a suffixed findings
  artifact, update `currentFindings`, run the [verdict check](#verdict-check), and stop again at
  `findings_review`.
- If the human approves a set of findings, record exactly that set, including edits, as the
  approved posting scope, and set stage `posting`. The approval does not change `state.json`
  `verdict`. To change the verdict, request revised findings, which get their own verdict check.

Never infer approval from silence or from approval recorded in another run.

## Posting

Re-fetch the pull request head SHA and compare it to the one recorded at intake. If it has moved,
stop and require the findings to be reviewed again before posting, since inline diff positions are
anchored to a specific commit. In autonomous mode, on the first move re-fetch the diff and comments
into `diff-2.patch` and `existing-comments-2.md`, update `pullRequest.headSha`, `currentDiff`,
and `currentComments`, review again, and set `autoReReviews` to 1. The new findings artifact clears
the earlier approval, goes through the
[verdict check](#verdict-check), then through the autonomous evaluation under Reviewing again,
including the escalation check and the 10-finding cap. On a second move, write a `needs-you` outcome
(`R2`) and stop; the run stays manual.

Invoke the native Commenter with only the approved posting scope and the current head SHA. The
Commenter posts one pull-request review with `event: COMMENT`, anchoring each finding that names a
concrete file and line as an inline comment, and folding any other approved finding into the
review's top-level body. It must never use `APPROVE` or `REQUEST_CHANGES`, and never merge, close,
or edit the pull request's title, description, or labels.

The review's top-level body always starts with the `Verdict:` and `Findings:` lines built from
`state.json` `verdict` in the outcome-block form. The Commenter adds them and drops any such line
already in the approved summary, so the posted review carries the Coordinator's verdict, not the
Reviewer's. If the current findings artifact reports `No findings.`, the Commenter submits exactly
one `COMMENT` review whose body is those two lines followed by a statement that the review found
no new issues, and never `APPROVE`. The verdict can still be `changes needed` when a blocking
existing comment is still open. In autonomous mode `outcome.md` reports this as `delivered`.

Persist the exact result to `posted.md`, record the posted comment IDs and URLs in `state.json`,
and set stage `posted` or `posting_blocked`. In autonomous mode, also write `outcome.md`, where
`delivered` means posted.
