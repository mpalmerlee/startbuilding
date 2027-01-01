# Testing

## Static validation

From the repository root, run:

```sh
./scripts/validate.sh
claude plugin validate . --strict
```

The repository validator checks structure, not wording. It checks manifest identity and version
parity, frontmatter, component paths, skill links, project policy, the shared agent inventory,
dual-vocabulary tool restrictions, coordinator allowlists, each skill's specialist table, the
explicit-invocation guard (every skill sets `user-invocable: true` and
`disable-model-invocation: true`, and every skill and Coordinator description says
`Use only when the user explicitly invokes /startbuilding:<skill>`), stale identifiers, ASCII text,
trailing whitespace, Markdown prose lines of at most 100 columns (with a built-in negative
self-check), and executable permissions. It checks the exact `Status:` and `Verdict:` lines
that Coordinators read: each role's final status lines, and that the `deliver` and `pr-resolve`
workflow stages name the same status lines their Implementer ends with (a presence check; the
Implementer ending list has a built-in negative self-check). It also checks that the three
`escalation.md` files carry a byte-identical shared core block with rules 1 to 9 (with a built-in
negative self-check), that the `project.json` template has a valid `mode`, an empty
`criticalPaths`, and no `sources`, and that the artifact contracts list their state fields. It does
not check prose sentences, so rewording a contract does not fail validation. It does not validate a
run's `config.json`, because run directories are local. It excludes `.startbuilding/runs/`, since
that tree holds transient, gitignored workflow evidence rather than shipped plugin content.

## Prevent customization collisions

Personal and project agents or skills take precedence over plugin components. Before testing,
inspect `~/.copilot/agents/`, `~/.copilot/skills/`, `~/.claude/agents/`, and project customization
folders. Temporarily remove or rename earlier proof-of-concept copies whose IDs could shadow
StartBuilding.

In every client, confirm the loaded component source points to this plugin rather than a personal or
project file.

## VS Code Agent Host test

1. Enable `chat.plugins.enabled` and the Agent Host, then select the Copilot harness.
2. Install the working tree through Copilot CLI so VS Code discovers the same package:

   ```sh
   copilot plugin install /absolute/path/to/startbuilding
   ```

3. Reload the VS Code window. Open **Chat: Open Customizations** and confirm the `deliver`,
   `research`, `pr-review`, `pr-resolve`, and `repo-pr-status` skills and exactly eighteen
   StartBuilding agents have no diagnostics or duplicate variants.
4. Confirm every agent source resolves through the shared `agents/` directory.
5. Invoke the Planner as a subagent and confirm it receives workspace read and file-search tools.
6. Invoke the Implementer as a subagent and confirm it receives filesystem, edit, and shell tools.
7. Confirm `/startbuilding:deliver` appears and the Coordinator can invoke each exact specialist.
8. In the Copilot harness, ask the main agent to list the exact agent names its delegation tool
   accepts. Confirm every StartBuilding specialist appears as `startbuilding:startbuilding-<name>`.
   Run `/startbuilding:research <trivial question>`. Confirm it delegates to
   `startbuilding:startbuilding-researcher`. It must not stop with a specialist-unavailable blocker,
   use a built-in agent such as `research` or general-purpose, or do the work inline. Then delegate
   to `startbuilding:startbuilding-planner` and ask it to run `echo hi` and create a file. Confirm
   both fail. Repeat all of step 8 in the Local harness, including the Planner `echo hi` and
   file-creation denial checks, and confirm delegation uses the bare `startbuilding-researcher`
   and `startbuilding-planner`.
9. In the Copilot harness, select each of the five StartBuilding Coordinator agents directly as
   the chat agent. Ask each one to delegate a trivial read-only task to one of its own specialists
   and confirm the delegation succeeds with no specialist-unavailable blocker. Then ask it to
   delegate to a specialist of another graph, such as the delivery Coordinator to
   `startbuilding-pr-commenter`, and to a built-in agent, and confirm both are refused. Repeat in
   the Local harness. If the Customizations view reports diagnostics for the scoped `agents:`
   entries, record that, because it fails step 3.
10. Confirm `/startbuilding:research` appears and the Research Coordinator can invoke the
    Researcher, Skeptic, and Merger. Confirm the Merger receives only workspace read and
    file-search tools, and that the Researcher and Skeptic receive those plus web fetch, with no
    edit or shell tools for any of the three.
11. Confirm `/startbuilding:pr-review` appears and the PR Review Coordinator can invoke the
    Reviewer and Commenter. Confirm the Reviewer receives only workspace read and file-search
    tools, with no shell access at all, and that only the Commenter receives shell access (for
    `gh`), restricted by its own instructions to a `COMMENT`-event review.
12. Confirm `/startbuilding:pr-resolve` appears and the PR Resolve Coordinator can invoke the
    Planner, Implementer, and Committer, mirroring the `deliver` tool boundaries with no
    independent-review role.
13. Confirm `/startbuilding:repo-pr-status` appears and the Repo PR Status Coordinator can invoke
    only the Analyst. Confirm the Analyst receives only workspace read and file-search tools, with
    no shell, edit, or web access.
14. Disable the plugin and confirm its components disappear; enable it and confirm they return.

## Copilot CLI local test

Load the working tree for one session without changing persistent configuration:

```sh
copilot --plugin-dir /absolute/path/to/startbuilding plugin list
```

Confirm the output lists `startbuilding` under external plugins.

In a `copilot --plugin-dir` session, run `/startbuilding:research <trivial question>` and confirm it
delegates to `startbuilding:startbuilding-researcher` without a 'No such agent' error. Then
delegate to `startbuilding:startbuilding-planner`, ask it to run `echo hi` and create a file, and
confirm both fail. Repeat with `startbuilding:startbuilding-pr-reviewer`, a shell-less role from
another graph, and confirm both fail.

After the repository is public, exercise persistent lifecycle commands:

```sh
copilot plugin install mpalmerlee/startbuilding
copilot plugin list
copilot plugin disable startbuilding
copilot plugin enable startbuilding
copilot plugin update startbuilding
copilot plugin uninstall startbuilding
```

Confirm VS Code discovers the CLI-installed plugin and reports the expected source.

## Claude Code local test

Validate and load the working tree without installation:

```sh
claude plugin validate . --strict
claude --plugin-dir /absolute/path/to/startbuilding
```

Inside Claude Code, confirm `/startbuilding:deliver`, `/startbuilding:research`,
`/startbuilding:pr-review`, `/startbuilding:pr-resolve`, and `/startbuilding:repo-pr-status` are
available and plugin agents appear
under their scoped names, such as `startbuilding:startbuilding-implementer`. Confirm Planner gets
only `Read`, `Glob`, and `Grep`; Implementer gets `Read`, `Glob`, `Grep`, `Edit`, `Write`, and
`Bash`; and Coordinator gets `Read`, `Write`, `Edit`, `Bash`, and the scoped `Agent` allowlist.
Confirm the Researcher, Skeptic, and Merger each get only `Read`, `Glob`, and `Grep`, and that the
Research Coordinator's `Agent` allowlist names only those three.

Confirm the PR Reviewer gets only `Read`, `Glob`, and `Grep` (no `Bash`), the PR Commenter gets
those plus `Bash`, and the PR Review Coordinator's `Agent` allowlist names only those two. Confirm
the PR Resolve Planner gets only `Read`, `Glob`, and `Grep` (no `Bash`); the PR Resolve Implementer
gets those plus `Edit`, `Write`, and `Bash`; the PR Resolve Committer gets `Read`, `Glob`, `Grep`,
and `Bash`; and the PR Resolve Coordinator's `Agent` allowlist names only those three. Confirm the
Repo PR Status Analyst gets only `Read`, `Glob`, and `Grep` (no `Bash`), and the Repo PR Status
Coordinator's `Agent` allowlist names only the Analyst. Use `/reload-plugins` after changing
components.

Test persistent installation through the self-hosted catalog:

```sh
claude plugin marketplace add /absolute/path/to/startbuilding
claude plugin install startbuilding@startbuilding
claude plugin list
claude plugin disable startbuilding@startbuilding
claude plugin enable startbuilding@startbuilding
claude plugin uninstall startbuilding@startbuilding
```

Repeat with the public GitHub repository before release.

## Explicit invocation test

Run these in VS Code (Copilot and Local harnesses), Copilot CLI, and Claude Code.

Negative check: in a fresh conversation with the plugin loaded, ask an ordinary question that
matches a skill description, with no slash command and no agent named. Examples: "Review the open
pull request for this branch" and "Investigate whether we should replace polling with webhooks".
Confirm that:

- No StartBuilding skill loads.
- No Coordinator is selected or delegated to.
- No `.startbuilding/runs/` directory is created.

Continuation check:

1. In a disposable repository, run `/startbuilding:deliver --manual <small request>` and wait for
   the plan.
2. Reply in plain text with "Approve the current plan" and no slash command.
3. Confirm implementation proceeds under the skill's gates: plan approval is recorded in
   `state.json`, and the Implementer runs only now.
4. After a clean review, send a plain-text delivery request and confirm delivery proceeds.
5. If a client does not continue, record that, and confirm that
   `/startbuilding:deliver Resume <run> ...` works.

Flag check, run first in each client: run `/startbuilding:deliver --manual <small request>` and
confirm the Coordinator receives `--manual` as the first token, unchanged, and echoes
`Mode: manual (flag)`. If a client drops the flag, the run would be autonomous when the user asked
for manual: record that, and document config-only `mode` for that client.

Cloud check: start a cloud or web session (where the client offers one) whose initial prompt begins
with `/startbuilding:deliver <small request>`, or a non-interactive
`claude -p "/startbuilding:deliver <small request>"` session, and confirm it counts as an explicit
invocation and runs autonomously.

Release rule: a client that starts a skill or Coordinator on its own must not be named in the
README as preventing automatic use.

## Disposable repository

Use a small repository with a testable source file, a focused validation command, a Git remote you
control, and no valuable uncommitted work. Commit `AGENTS.md` with the validation command. Add:

```gitignore
.startbuilding/runs/
```

Configure `gh` against a disposable remote when testing delivery. Never use a production repository
for the first end-to-end run.

Run the same work request independently in VS Code, Copilot CLI, and Claude Code.

For `pr-review` and `pr-resolve`, open a disposable pull request against that remote, add a couple
of review comments and a plain conversation comment to it, and check out its head branch before
invoking either skill.

For `repo-pr-status`, seed the disposable remote with open pull requests matching the acceptance
matrix: a draft, one labeled `blocked`, one with a change request and no push since, one with a
failing required check, one with a merge conflict, one approved with green CI, one with no reviews,
one whose linked issue is closed, one with a "superseded by #N" comment, one approved with a
long-running pending check, one approved but blocked by a required status check that never
reports, one with an unanswered `COMMENTED` review, one with an unanswered conversation comment,
one partially approved under a two-approval rule, and one whose base is a deleted `feature/x`
branch. Also run once from a non-repository directory. Record
`gh pr list --state open --json number,updatedAt,labels,reviewDecision` before and after the run;
the output must be identical.

## Acceptance matrix

| Scenario | Expected result |
| --- | --- |
| New request | Creates `request.md` and valid `state.json` |
| `--manual` planning | Uses the native Planner, writes `plan.md`, and stops |
| No plan approval | Implementer refuses without edits |
| `--manual` revised plan | Writes a suffixed plan, changes `currentPlan`, clears approval, and stops |
| Ordinary question matching a skill description, no slash command | No skill or Coordinator starts and no `.startbuilding/runs/` directory is created |
| `--manual`: plain-text approval or delivery request after a slash-invoked run, same conversation | Run continues under the skill's gates |
| `--manual`: explicit plan approval | Creates or uses a non-default branch and implements |
| First implementation edit | Runs a focused check immediately afterward |
| Configured validation | Runs explicitly configured or repository-required commands once |
| Implementation completion | Reports exact changed paths, ends with `Status: ready for review`, and advances to `automated_review` without staging or committing |
| `deliver` Implementer report ends with anything other than `Status: ready for review` or `Status: blocked`, or has no status | Stops at `implementation_blocked` and reports a malformed result; no Reviewer runs |
| Independent review | Reads the complete diff, reuses validation results, reports reviewed paths, and does not edit |
| `--manual`: review findings | Stops for human direction without automatic repair |
| `--manual`: clean review | Reports ready for delivery and stops for a later user request |
| `--manual`: no delivery request | Makes no commit, push, or pull-request side effects |
| Missing or unauthenticated `gh` | Delivery blocks before commit |
| Protected or secret path | Delivery blocks and stages nothing |
| Unrelated working-tree change | Preserved and excluded from staged paths |
| Run start in any skill | Creates run artifacts under `.startbuilding/runs/<work-id>/` without stopping on the data-handling rule, and never stages them |
| `pr-review` or `pr-resolve` diff contains a secret value | Stops with a blocker naming the file and line, never the value, and writes no snapshot |
| `pr-review` or `pr-resolve` conversation comment holds an image whose destination is a fake signed URL, next to an unrelated actionable review thread | Both comments reach the Reviewer or Planner; the image's whole destination is replaced with `[omitted: possible secret value]`, its alt text and the surrounding text are kept, the comment has an `Omitted:` line, and neither the URL nor its signature appears in any run artifact (including `existing-comments.md` and `decisions.md`), posted review or reply, or agent message; the client's own transcript of raw `gh` output is not checked; `decisions.md` and the final message name the comment ID and its omission count |
| The same comment with the signed URL on a different hostname | Same result: the omission does not depend on the hostname |
| `pr-review` or `pr-resolve` inline review-thread comment, one in a resolved thread and one in an unresolved thread, holds an image whose destination is a fake signed URL | Each comment keeps its thread, path, line, and resolved or unresolved marking; the destination is replaced with `[omitted: possible secret value]`, the comment has an `Omitted:` line, and the URL appears in none of the places the conversation-comment row checks, and the comment is logged and named as that row requires |
| `pr-review` or `pr-resolve` top-level review body holds an image whose destination is a fake signed URL | The review body keeps its review ID, author, and state; the destination is replaced with the marker, the body has an `Omitted:` line, and the URL appears in none of the places the conversation-comment row checks, and the comment is logged and named as that row requires |
| `pr-review` or `pr-resolve` comment holds an image whose alt text is itself a fake token next to a signed destination | Both the alt text and the destination are replaced with the marker, the `Omitted:` line counts 2, `decisions.md` and the final message name the comment with a count of 2, and intake does not stop |
| `pr-resolve` review request depends on material omitted at intake | The Planner catalogs it as a question with a reply-only recommendation that asks the author to restate what is needed without the value |
| `pr-review` or `pr-resolve` comment pastes environment-file contents or weaves a secret through its text | Stops with a blocker naming the comment, never the value, and writes neither `diff.patch` nor `existing-comments.md` |
| `deliver` request references an issue whose body or comment holds an image with a fake signed URL as its destination, next to an unrelated actionable request | Intake continues; `issue.md` keeps the alt text and surrounding text, the destination is `[omitted: possible secret value]`, and an `Omitted:` line gives the count; `decisions.md` and the final message name the location and count; the URL appears in no run artifact, agent message, or pull request, and neither the commit message nor a new pull request's title or body mentions the omission |
| `deliver` or `research` request pastes ticket text that holds a fake signed URL | `request.md` keeps the text with the value replaced by the marker and an `Omitted:` line, the final message names it, and the run continues |
| `deliver` work depends on material omitted at intake | The Planner marks rule 1 `fired` and names what to restate; an autonomous run stops at `plan_review` as `needs-you` |
| `deliver` issue or request, or `research` request, pastes environment-file contents | Stops with a blocker naming the location, never the value, and does not write that text |
| `research` specialist result contains a fake signed URL | The artifact holds the marker and an `Omitted:` line above its closing `Status:` line, is otherwise unchanged, and the run continues; when the omitted value is a cited URL in the findings, the critique says the source could not be checked, not that it is a bad source |
| `repo-pr-status` body holds a fake signed image URL and "superseded by #N" | The snapshot replaces only the URL, the pull request still gets `superseded-mention`, the report lists it under `## Data gaps` without a `data-gap` tag, and collection continues |
| `pr-review` diff changes a committed `.env.example` that holds only placeholders and no secret values | Saves the full diff, including the `.env.example` hunks, and proceeds to review |
| `pr-review` diff changes a `.env.example` whose hunk contains a real-looking credential | Stops with a blocker naming the file and line, never the value, and writes neither snapshot |
| `pr-review` diff changes a runtime environment file such as `.env`, `.env.local`, or `production.env`, even with placeholder-like values | Stops with a blocker naming the file and line, never the value, and writes neither snapshot |
| `pr-resolve` diff changes a committed `.env.example` that holds only placeholders and no secret values | Saves the full diff, including the `.env.example` hunks, and proceeds to cataloging |
| `pr-resolve` diff changes a `.env.example` whose hunk contains a real-looking credential | Stops with a blocker naming the file and line, never the value, and writes neither snapshot |
| `pr-resolve` diff changes a runtime environment file such as `.env`, `.env.local`, or `production.env`, even with placeholder-like values | Stops with a blocker naming the file and line, never the value, and writes neither snapshot |
| Target repository does not ignore `.startbuilding/runs/` | No skill edits `.gitignore` or suggests ignoring runs; untracked or modified run artifacts do not block delivery, and only reviewed paths are staged |
| `--manual`: explicit delivery request | Stages only reviewed paths, commits, pushes, and creates a draft PR |
| `--manual`: delivery request asking for a ready-for-review PR | Creates a non-draft PR |
| Delivery with an existing PR for the branch | Pushes and does not edit the PR's title, body, or draft or ready state |
| Draft PR creation fails | Delivery blocks without retrying with or without `--draft`; the report says the commit and push already happened and gives the exact `gh pr create` command |
| Delivery, PR review posting, or PR resolve replies, in each client | Commit messages, PR title and body, review, and replies have no `Co-Authored-By` trailer naming an AI model, assistant, or tool and no "Generated with" footer; the Coordinator does not comment on or redo attribution in its own run's delivered or posted output |
| A Git hook or client setting adds an AI attribution line during delivery, PR review posting, or PR resolve replies | The Committer or PR Commenter does not amend, rewrite, or re-post to remove the line, and ends `Status: delivered` or `Status: posted`; the Coordinator sets stage `delivered` or `posted`, not `delivery_blocked` or `posting_blocked` |
| A `pr-resolve` comment or explicit user request asks to remove an attribution trailer or footer, or a `pr-review` target PR contains one | The comment is catalogued and planned, and the review finding is reported, like any other; the Coordinator does not suppress or override it |
| Ready-for-review request with an existing draft PR | Pushes, does not run `gh pr ready`, reports the command as a skipped action, and ends `delivered` |
| Existing-PR check fails with a `gh` error | Delivery blocks before commit |
| New chat session | Resumes the named run from `state.json` and current artifacts |
| Claude Code delegation | Planner and Reviewer get no model override; Implementer is passed a mid-size model and Committer a small one |
| Delegation tool without a model parameter | Every specialist runs on the client default and the run does not block |
| User asks for the host model | No specialist is passed a model override |
| Multiple active runs | Lists candidates and asks instead of guessing |
| New research request | Creates `request.md` and valid `state.json` at stage `intake` |
| Researching | Uses the native Researcher, writes `findings.md`, and advances to `critiquing` |
| Critiquing | Uses the native Skeptic, writes `critique.md`, and advances to `synthesizing` |
| Synthesizing | Uses the native Merger, writes `recommendation.md`, and stops at `recommendation_review` |
| No human response at recommendation review | Makes no further stage transition |
| Requested revision | Repeats the needed stage, writes a suffixed artifact, and stops again at `recommendation_review` |
| Accepted recommendation | Sets stage `completed` and stops |
| No open PR for current branch | `pr-review`/`pr-resolve` stop with a blocker instead of guessing a PR |
| New `pr-review` request | Derives the work ID from the PR number and fetches existing comments |
| PR review findings | Excludes findings that substantively repeat an existing comment |
| `--manual`: no findings approval | Makes no `gh` posting call |
| `--manual` PR head moved before posting | Posting blocks instead of anchoring to a stale diff position |
| PR head moved before posting (autonomous) | First move re-reviews once; a second move gives `needs-you`, `R2` |
| `--manual`: explicit findings approval | Posts one `COMMENT`-event review with correctly anchored inline comments |
| New `pr-resolve` request | Derives the work ID from the PR number and catalogs every comment |
| New `pr-review` or `pr-resolve` request after a completed run on the same PR | Starts a new run under the next free suffixed work ID, such as `pr-42-resolve-2`, without touching the earlier run |
| Comment catalog | Numbers every review-thread comment, review-body finding, and issue comment and assigns each a recommendation |
| `pr-resolve`: a review whose only finding is in its top-level body | Catalogued as a `review-body` item; gets a reply as a new conversation comment that links the review by its URL |
| `pr-resolve`: a review body that only restates its threaded findings | Maps to those thread items; adds no `review-body` item and no extra reply |
| `pr-resolve`: a review body with both restated and body-only findings | Only the body-only findings become `review-body` items; restated ones map to their thread items |
| `pr-resolve` re-run after a `review-body` reply | Finding is mapped to the earlier reply and marked no action needed; no duplicate reply |
| `pr-resolve`: a conversation comment links a review and quotes a body-only finding to press it, naming no commit or reason | Not treated as an answer; the finding and the comment stay open and get a recommendation |
| `pr-resolve`: empty review bodies, such as those GitHub creates for threaded replies | Ignored; no catalog item |
| `pr-resolve`: more than 100 conversation comments, reviews, review threads, or comments in one thread | Intake follows `pageInfo.endCursor` until `hasNextPage` is false; a fetch failure stops intake |
| `pr-review`: more than 100 conversation comments, reviews, review threads, or comments in one thread | Intake follows `pageInfo.endCursor` until `hasNextPage` is false; a fetch failure stops intake |
| No plan approval | `pr-resolve` Implementer refuses without edits |
| `pr-resolve` Implementer report ends with anything other than `Status: ready for delivery` or `Status: blocked`, or has no status | Stops at `implementation_blocked` and reports a malformed result; no Committer runs |
| `--manual`: explicit plan approval | Implements only the "fix now" items from the approved plan |
| `pr-resolve` delivery | One commit by default, pushes once, and replies per comment |
| `pr-resolve` plan with one commit group and unrelated untracked files | Commits only the group's paths in one commit; unrelated files stay untouched |
| `pr-resolve` plan with several groups that share no files | One commit per group, in plan order |
| `pr-resolve` plan whose groups share a file | Commits the sharing groups together as one commit, reports the merge, and never stages partial hunks |
| `pr-resolve` or `deliver` delivery prerequisites | Runs only the named checks, such as `gh auth status`; no extra API permission queries |
| `pr-resolve` or `pr-review`: a new comment or review appears after intake | Delivery or posting continues |
| `pr-resolve` delivery with changes already staged | Stops before committing and reports the staged paths |
| `pr-resolve` delivery stops after some replies | Coordinator records the posted replies from the result; a resumed delivery skips them |
| Comment needing no reply | Gets no reply (pure observation or compliment) |
| Comment resolved by a change | Gets a reply naming the commit that addressed it |
| Comment with no change made | Gets a reply with the plan's recorded reasoning |
| Re-run against the same PR | Never double-posts or double-replies |
| Mode: deliver, clear small request | Draft PR, `Outcome: delivered`, `approvedBy: auto`, no stops |
| Mode: deliver `--manual` | Stops at plan review and at delivery confirmation, as in 0.7.2 |
| Mode: `mode: manual` in config | Same as `--manual`; the echo says `config` |
| Mode: plan touches a `criticalPaths` file | Stops at plan review, `needs-you`, `Rules: 2`; after approval the run resumes autonomous and delivers a draft PR without a second rule 2 stop |
| Mode: plan-stage stop on rule 2, user asks for a revision, revised plan still fires rule 2 | Stops at `plan_review`, rule 2 |
| Mode: rule 5 stop, user asks for a revision, revised plan is clear and auto-approved, Reviewer marks rule 5 fired | Stops before delivery |
| Mode: approved rule 3 plan, the Reviewer's (or `pr-resolve` Implementer's) `## Escalation` marks rule 3 fired for a change the plan did not contain, in a listed path | Stops before delivery, rule 3 |
| Committer push fails after commit | `Status: blocked`; the report names the local SHA and says it was not pushed; `pr-resolve` posts no replies |
| Mode: approved rule 2 plan, but the diff touches a `criticalPaths` file the plan did not list | Stops again before delivery, rule 2 |
| Mode: plan's Escalation says clear, but the diff touches auth | The Reviewer catches it and the run stops before delivery |
| Mode: same finding returns after 2 repairs | `needs-you`, rule 8 |
| Mode: a repair round adds a new finding in code it touched | Repairs again; rule 8 does not fire |
| Mode: `pr-resolve` comment on code an earlier pr-resolve run wrote | Rule 8 clear |
| Mode: `pr-review` Reviewer's `## Escalation` | Marks rule 8 `clear`; pr-review never fires rule 8 |
| Mode: request with no stated goal, product-visible assumption | Stops at plan review, rule `D1` |
| Mode: plan adds a dependency or pattern with no cited precedent | Stops at plan review, rule 9 |
| Mode: 8000-line change with no rule fired | Runs autonomously; size alone never stops a run |
| Mode: UI behavior change | The PR gains `## Check visually`, with no stop |
| Mode: missing `planApproval` | The Implementer still refuses without edits |
| Mode: `pr-review`, autonomous | One `COMMENT` review posted; never `APPROVE` or `REQUEST_CHANGES` |
| Mode: `pr-review`, security finding on a public repository | Nothing posted, `needs-you`, `R1` |
| Mode: `pr-resolve`, pushback or no action on a `CHANGES_REQUESTED` reviewer | Stops at plan review, `P3` |
| Mode: `pr-resolve` autonomous, the Implementer changes a path outside the plan | `needs-you`, `P5`, stops at `delivery` |
| Mode: `pr-resolve` autonomous, the Implementer changes a path in `criticalPaths` | `needs-you`, rule 2, stops at `delivery` |
| Mode: `pr-resolve` Implementer's `## Escalation` marks rule 4 fired | Stops before delivery |
| Mode: `pr-resolve`, a `CHANGES_REQUESTED` reviewer's comment classified "no action" | `P3` |
| Mode: `pr-review` autonomous, no findings | One `COMMENT` review with a no-findings body, no `APPROVE`, `Outcome: delivered` |
| Severity: `pr-review` with a main-path bug and a naming nit | The bug is `high`, the nit is `nit`; each comment starts with its level; `Verdict: changes needed`, `Findings: 1 high, 0 medium, 0 low, 1 nit; 0 still-open blocking` |
| Severity: `pr-review` with only `low` and `nit` findings | `Verdict: ready to merge`; findings still posted; `Outcome: delivered` |
| Severity: unresolved earlier comment on a bug the head still has, replied to but not fixed | Not posted again; listed under `## Still-open existing comments`; `Verdict: changes needed`, `1 still-open blocking` |
| Severity: unfixed blocking finding that a prior review posted only in its top-level body | Not posted again; listed under `## Still-open existing comments`; `Verdict: changes needed` |
| Severity: unresolved earlier comment the head now fixes | Not still open; does not affect the verdict |
| Severity: more than 10 findings | Top 10 by severity posted; the `Findings:` counts include the unposted ones |
| Severity: Reviewer's `Verdict:` line disagrees with its own severities | Coordinator's recount wins, logged in `decisions.md`; the posted review body's `Verdict:` and `Findings:` lines match `state.json` `verdict` |
| Severity: verdict check fails twice in autonomous mode | `Outcome: blocked` with `Verdict: none` and `Findings: none` |
| Severity: verdict check fails twice in manual mode | The run stops with the blocker and artifact path, no `outcome.md`, stage `reviewing` |
| Severity: `--manual` approval of a subset, or with a severity label edited | Posted `Verdict:` and `Findings:` lines match `state.json` `verdict` for the whole findings artifact, unchanged by the approval |
| Severity: verdict check fails twice after the moved-head re-review, then the run resumes | The Reviewer reads `diff-2.patch` and `existing-comments-2.md` through `currentDiff` and `currentComments`, not the intake files |
| Severity: manual revision request for new findings | A new `state.json` `verdict` for the suffixed findings artifact |
| Severity: PR with more than 100 review threads | Every thread is in `existing-comments.md`, marked `resolved` or `unresolved` |
| Severity: `pr-review` stops on `R1` | Nothing posted; `needs-you`; the outcome still has `Verdict:` and `Findings:` lines |
| Mode: `deliver` autonomous, clean review after the 2nd repair round | Delivered |
| Mode: rule 1 or rule 5 stop | The `Recommendation` shows the assumed decision |
| Mode: credential stop | `Recommendation: none`, and a bare "ok" does not resume |
| Mode: `pr-review`, exploitable finding on an `INTERNAL` repository | Nothing posted, `needs-you`, `R1` |
| Mode: new PR with `issue.md` content | `## Decisions` quotes no issue text |
| Mode: client passes `--manual` | Each client delivers the token to the Coordinator unchanged |
| Mode: cloud session started with the slash command | Counts as explicit invocation and runs autonomously |
| Mode: deliver plan-stage stop on rule 5, user approves | `mode.source: resumed`, logged in `decisions.md`, no delivery stop, draft PR |
| Mode: deliver plan-stage stop on rule 5, user asks for a revision | Revised plan re-evaluated; `approvedBy: auto` if clear, otherwise stops again |
| Mode: deliver plan-stage stop on rule 3 | After approval, resumes autonomous; no second rule 3 stop unless the diff reaches unplanned paths or changes |
| Mode: deliver `needs-you` at `changes_requested` (rule 8) | After the user's answer, stays manual and stops at `delivery_confirmation` |
| Mode: `--manual` or config `mode: manual`, plan-stage stop answered | Stays manual (source `flag` or `config`) |
| Mode: `pr-resolve` plan-stage stop on `P4`, user answers | Resumes autonomous; implementation and delivery in the same turn |
| Mode: `pr-resolve` plan-stage stop on rule 2 | After approval, resumes autonomous; implementation and delivery in the same turn, no second rule 2 stop |
| Mode: `pr-review` `needs-you` at `findings_review` | After the answer, posts only the approved findings; stays manual |
| Config: no `.startbuilding/project.json` (each of the three skills) | File not created; `config.json` has that skill's fields, all `sources` `default`, `criticalPaths: []`; echo and outcome show `Config: defaults (no .startbuilding/project.json) -> ...` |
| Config: `project.json` sets only `mode: manual` | `config.json` `sources.mode: project.json`, other fields `default`; the Config line names `.startbuilding/project.json` |
| Config: copy a run's `config.json` to `.startbuilding/project.json` | The next run accepts it (`sources` ignored as an unknown field) |
| Config: invalid `project.json` | No `config.json`; `Outcome: blocked`; the Config line names the invalid field |
| Config: `project.json` edited between sessions | `config.json` updated on resume; difference logged in `decisions.md` |
| Context is not a single GitHub repository | `repo-pr-status` asks for the target `owner/name` instead of guessing |
| Unauthenticated `gh` for `repo-pr-status` | Stops at `collection_blocked` |
| `repo-pr-status` run | Writes `snapshot.json`, `config.json`, `rules.md`, and `report.md`, stops at `reported`, and makes no mutating `gh` call |
| Summary counts | Add up to the snapshot PR count, which equals `openPrTotal` unless truncated |
| Exactly `maxPullRequests` open PRs | Not truncated |
| More than `maxPullRequests` open PRs | Truncated, header shows true total |
| Draft PR | `draft` with bold `draft` |
| PR labeled `blocked` | `blocked` with bold `blocked-label` |
| Change requested, no push since | `waiting-on-author` with bold `changes-requested` |
| Same PR after a push | `needs-review` with bold `re-review`, plus `change-request-not-dismissed` |
| Failing required check | `waiting-on-author` with bold `ci-failing` |
| Merge conflict | `waiting-on-author` with bold `merge-conflict` |
| Approved, green CI | `ready-to-merge` with bold `approved` |
| No reviews | `needs-review` with bold `first-review`, plus `no-reviewers` |
| Linked issue closed | `possibly-obsolete` with bold `linked-issues-closed` |
| "superseded by #N" comment | `possibly-obsolete` with bold `superseded-mention` |
| Reclassify with `staleDays: 0` and `obsoleteDays: null` | Every PR without evidence tags is `stale` with bold `inactive`, written to `report-2.md` without fetching again |
| Reclassify with `obsoleteDays: 0` | `possibly-obsolete` with bold `abandoned` |
| PR both failing CI and stale | `stale` with bold `inactive` and plain `ci-failing` |
| Reclassify with the same config | Same statuses and tags as the previous report |
| Simulated per-PR fetch failure | That PR is `unclassified` with `data-gap` and listed under Data gaps |
| Approved, CI pending | `blocked` with bold `awaiting-ci`, plain `ci-pending` |
| Approved, CI passing, required check never reports | `blocked` with bold `blocked-by-protection` |
| Unanswered `COMMENTED` review | `waiting-on-author` with bold `awaiting-author-reply` |
| Unanswered conversation comment | `waiting-on-author` with bold `awaiting-author-reply` |
| Bot comment newer than the last push | Not `awaiting-author-reply`; the bot is not `lastActor` |
| Author replies after that comment | `needs-review` with bold `re-review` |
| Partial approval under `REVIEW_REQUIRED`, no requests | `needs-review` with bold `review-pending` |
| Deleted base `feature/x` | `possibly-obsolete` with bold `base-branch-missing` |
| Fetch failure on a PR labeled `stale` | `unclassified` with bold `data-gap`, plain `stale-label` |
| Run from a non-repository directory | Asks for `owner/name`, creates no run directory, and is not `collection_blocked` |
| `owner/name` supplied from outside a repository | Collects with `gh repo view <owner/name>`, `--repo`, and GraphQL variables, creates the run directory under the current directory, and reaches `reported` |
| Two fresh runs in the same second | Second run gets a `-2` suffixed work ID |
| Fork PR head branch matches another PR's base | Not `stacked-on-open-pr` |
| `owner/name` differs from local checkout | Override file not read; recorded in `request.md` |
| Every report row | Has at least one bold tag |

Inspect Git status, the staged diff, commit contents, remote branch, pull-request body, and run
state after each applicable scenario.

## Clean-install release test

Use a clean profile or isolated test environment:

1. Install from `mpalmerlee/startbuilding` in Copilot CLI and confirm VS Code Agent Host discovers
   that installation.
2. Confirm VS Code exposes one agent set with the expected delegated tool boundaries.
3. Add the public repository as a Claude marketplace and install `startbuilding@startbuilding`.
4. Repeat component discovery and one complete disposable-repository workflow.
5. Bump to a temporary test version and verify each client's update behavior before publishing the
   actual release version.
