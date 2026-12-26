<!-- shared-escalation-core:start -->
# Escalation rules

An autonomous run stops only when an escalation rule fires. This file holds the rules shared by
every StartBuilding graph that supports `--manual`, followed by the rules of this skill. The
Coordinator copies it into the run directory as `escalation.md` at intake, so read-only specialists
read the run's copy.

## Mode

- The mode is `manual` only when the first token of the skill arguments is exactly `--manual`.
  Natural-language phrases such as "manual mode" or "ask me first" never count. Strip the token
  before recording the request.
- Precedence: `--manual`, then the `mode` field of `.startbuilding/project.json`, then
  `autonomous`. There is no `--autonomous` flag.
- Echo `Mode: <value> (<source>)` as the first line, then `Config: ...` as the second line.
  Sources are `default`, `flag`, `config`, `escalation`, `resumed`, and `legacy`.
- Record `"mode": {"value", "source", "reason", "rules"}` in `state.json`. `rules` lists the rule
  IDs that have fired: shared rules `1` to `9`, and this skill's own IDs. After a plan-stage answer,
  `rules` lists the rules the user answered.
- A `needs-you` stop sets `{"value": "manual", "source": "escalation", "reason": "<stage>: <rule
  ids>", "rules": <earlier rules plus the new ones>}`.
- Answering a stop at `plan_review` returns the run to autonomous mode when `mode.source` is
  `escalation`. Set `{"value": "autonomous", "source": "resumed", "reason": "user answered
  plan_review stop on <plan artifact> (rules <ids>)", "rules": <the same ids>}` and log the change
  in `decisions.md`. If the answer approves the plan, record the approval as `approvedBy: "user"`.
  If it asks for a revision, the revised plan goes through the normal autonomous evaluation. The
  `Recommendation` line of a plan-stage stop says which way the run will go.
- A run stops at most once per rule. A revised plan that fires any rule stops at `plan_review`
  again. When `planApproval.approvedBy` is `user`, a rule the user answered at `plan_review` does
  not stop the run again before delivery, unless the changed paths include a path that plan did not
  list, or the `## Escalation` evidence for that rule describes a change that plan did not contain.
  A rule that fires for the first time still stops the run.
- Every other stop keeps the run manual, and the user's answer is taken as the manual action for
  that gate.
- A manual mode whose source is `flag`, `config`, or `legacy` never returns to autonomous. An
  answer that starts with `--manual` sets source `flag`. Nothing else lowers the mode.
- A run whose `state.json` has no `mode` field resumes as `{"value": "manual", "source": "legacy",
  "reason": "run predates mode", "rules": []}`.

## Config

- Read `mode` and `criticalPaths` from `.startbuilding/project.json`. `criticalPaths` is a list of
  gitignore-style patterns and defaults to `[]`. Never create or edit `.startbuilding/project.json`.
- At intake, write `config.json` in the run directory with the shape of a valid `project.json`:
  `version: 1`, the fields listed under `## Config fields` below, and a `sources` object marking
  each value `default` or `project.json`. Leave out `validationCommands`. Never pre-fill
  `criticalPaths`. The `mode` value records the configuration layer only; `--manual` and
  escalation show up in `state.json` and the `Mode:` line.
- On resume, re-read `.startbuilding/project.json`. Write `config.json` if the run has none (a run
  from before 0.8.0). If the effective values changed, update it in place and log the difference
  in `decisions.md`.
- The `Config:` line has three forms:
  - `Config: defaults (no .startbuilding/project.json) -> .startbuilding/runs/<work-id>/config.json`
  - `Config: .startbuilding/project.json -> .startbuilding/runs/<work-id>/config.json`
  - `Config: invalid .startbuilding/project.json (<field or parse error>)`, which also ends the run
    as `blocked` without writing `config.json`.

## Shared rules

Stop and ask when any of these is true:

1. **The answer has to come from the user.** The work depends on a product decision, a credential,
   an account, or a fact the repository cannot show.
2. **Critical area.** A planned or changed path matches `criticalPaths`, or the work touches
   authentication, authorization, money, secrets, or deleting or exposing user data. The judgment
   is narrow: the change alters who can access what, or how secrets, money, or user data are
   handled. Code that only mentions organizations or tokens does not count.
3. **Hard to undo.** Schema or data migrations, deleting data, changes to a public API or published
   contract, release or version publishing, or infrastructure and deploy configuration.
4. **Weakening a check.** The work deletes, skips, or loosens an existing test, lint rule, or CI
   job, or changes expected values to make a check pass.
5. **A real design choice.** Two or more materially different approaches remain, and the
   repository's instructions and code do not pick one.
6. **Conflicts.** The request conflicts with repository instructions, or two inputs conflict, such
   as two review comments.
7. **Overlap with uncommitted work.** Unrelated local changes touch the paths the plan needs.
8. **No progress.** The same finding comes back after a repair, or a check stays red after a
   repair. New findings in code a repair touched are normal iteration, not a lack of progress.
   Never ship a red check as "pre-existing" or "flaky" without a stop.
9. **A new pattern.** For every mechanism the plan introduces, the Planner cites an existing
   repository file that already does it that way. A mechanism with no precedent fires this rule:
   a new dependency, a new architectural layer or pattern, a second way of doing something the
   repository already does, a new persistence store, queue, background job, or service, or new
   infrastructure such as CI workflows, containers, or cloud resources.

Size alone never fires a rule.

## Escalation section

The Planner (or the Reviewer) writes an `## Escalation` section that marks every rule, shared and
skill-specific, as `fired` or `clear` with its ID and one line of evidence. The Coordinator adds two
deterministic checks of its own: it matches `criticalPaths` against the planned or changed paths
(a match counts as rule `2`), and it intersects `git status` paths with the plan's paths (rule
`7`). An autonomous run continues only when the section and both checks are clear.

## Outcome

Every autonomous run ends in exactly one outcome. The Coordinator writes it to `outcome.md` (the
next suffixed name on a repeated stop) and repeats it as the final message:

```text
Outcome: delivered | needs-you | blocked
Run: .startbuilding/runs/<work-id>/
PR: <url or none>
Needs you: <one-line question>      # only for needs-you
Rules: <ids>                        # only for needs-you
Recommendation: <what a bare "ok" picks>
Config: <one of the three Config line forms>
```

A `needs-you` run is left at the matching manual gate, so a plain reply resumes it. The
`Recommendation` names the artifact it approves, for example `Approve plan-2.md`. For a rule 1 or
rule 5 stop it also states the assumed answer or chosen approach, for example `Approve plan-2.md
(assumes X; chooses A over B)`. When the answer needs a credential, an account, or a fact only the
user can supply, the line is `Recommendation: none (reply with <what is needed>)`. It names no
artifact, so a bare "ok" approves nothing.
<!-- shared-escalation-core:end -->

## Config fields

`mode` and `criticalPaths`.

## pr-review rules

- **R1. Exploitable security finding on a public repository.** A finding marked `Security:
  exploitable` on a repository whose `Visibility:` in `request.md` is `PUBLIC` or `INTERNAL`
  (compared without regard to case), or is missing or unrecognized. Only `PRIVATE` is clear.
  Posting it would disclose it, so stop instead.
- **R2. The head moved twice.** The pull request head moves during the run. Re-review once
  automatically, and stop if it moves again.
- **10-finding cap.** This is not a stop. Post the top 10 findings by severity (`high`, `medium`,
  `low`, then `nit`), record the rest in `decisions.md`, and do not post them.
- **Severity and verdict.** Every finding is `high`, `medium`, `low`, or `nit`. `high` and `medium`
  block merging; `low` and `nit` do not. A severity never fires a rule by itself, and a
  `changes needed` verdict is not a stop: the outcome is still `delivered` once the findings are
  posted. pr-review's outcome block adds two lines right after `PR:`:

  ```text
  Verdict: ready to merge | changes needed | none
  Findings: <n> high, <n> medium, <n> low, <n> nit; <n> still-open blocking | none
  ```

  The values come from `state.json` `verdict` on every outcome, including `needs-you` and
  `blocked`. When `verdict` is `null` or missing, for whatever reason (no findings artifact yet, a
  failed verdict check, or a run from before 0.9.0), the lines are `Verdict: none` and
  `Findings: none`. The verdict judges the diff and its comments only, not checks, conflicts, or
  approvals.
- **Checks that do not apply.** pr-review has no plan and makes no local edits, so the
  deterministic `criticalPaths` check and the rule 7 working-tree check do not apply to it.
  `criticalPaths` stays in `config.json` only for symmetry with the other skills.
- **Reading of the shared rules.** Rules 2 to 4 and 9 fire only when a finding itself asks for that
  kind of change, or when posting the finding would disclose something. Rules 1 and 6 apply as
  written, and rule 6 covers conflicting existing comments. Rule 8 does not apply: pr-review repairs
  nothing, so the Reviewer marks it `clear`. If any rule fires, nothing is posted.
  The outcome `delivered` means "posted".
