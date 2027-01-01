# StartBuilding

StartBuilding is a plugin framework for agentic graphs of specialist agents in VS Code, GitHub
Copilot CLI, and Claude Code. The graphs are autonomous by default, with explicit human gates on
request. Each graph is a resumable, file-backed workflow with named roles and least-privilege
tools. StartBuilding currently ships five
skill graphs:

- `deliver`: plans a change, implements it, reviews it, and delivers a draft pull request. It runs
  to the end on its own unless an escalation rule needs you; with `--manual` it spends no
  implementation tokens before plan approval and performs no Git delivery before you ask.
- `research`: investigates a technical question, gathers and critiques evidence, and synthesizes a
  recommendation for your review.
- `pr-review`: reviews the diff of the pull request for your current branch, skips anything
  already flagged on that PR, rates each finding by severity, says whether anything blocks the
  merge, and posts its findings as one review, or only the comments you approve with `--manual`.
- `pr-resolve`: catalogs and numbers every comment on the pull request for your current branch,
  plans the fixes, implements them once the plan is approved, and replies to each comment once
  it's addressed.
- `repo-pr-status`: reports on every open pull request in a repository, showing which are waiting
  on the author, need review, are ready to merge, are blocked, are drafts, are stale, or are
  possibly obsolete, with the reasons and a suggested next action for each. It never changes
  anything on GitHub.

StartBuilding uses the coding-agent host, Git, and local Markdown and JSON artifacts. It does not
run a background service, database, scheduler, or separate orchestration UI.

## How it works

StartBuilding coordinates the `deliver` graph's five focused roles:

- The **Coordinator** owns workflow state and delegates each stage.
- The **Planner** researches the repository and writes a concrete implementation plan. It cannot
  edit files or run commands.
- The **Implementer** applies an explicitly approved plan and runs focused validation. It cannot
  commit or push.
- The **Reviewer** independently checks the approved plan, implementation report, and complete
  working-tree diff. It cannot edit files.
- The **Committer** stages reviewed paths, commits, pushes, and creates a draft pull request (or
  pushes to an existing one without editing its title, body, or draft state) after an explicit
  delivery request. It cannot edit source code.

The delivery workflow is:

1. **Request**: StartBuilding records the work request in a local run directory.
2. **Plan**: the Planner researches the repository and produces a reviewable plan.
3. **Plan approval**: with `--manual`, StartBuilding stops, and implementation begins only after you
   explicitly approve the current plan. By default it records an automatic approval when every
   escalation rule is clear, and stops only when one fires.
4. **Implementation**: the Implementer creates or uses a non-default branch, makes the approved
   changes, adds tests where appropriate, and validates the result.
5. **Independent review**: the Reviewer inspects the full diff and reports correctness defects,
   regressions, security risks, and missing tests.
6. **Delivery confirmation**: with `--manual`, StartBuilding stops again and presents the review. A
   commit, push, or pull request requires a later explicit delivery request. By default, review
   findings within the plan's scope are repaired automatically (at most 2 rounds), and delivery
   follows when the review is clean and no rule fired.
7. **Delivery**: the Committer verifies the staged diff, creates a focused commit, pushes the
   branch, and creates a draft pull request with `gh`. An existing pull request only receives the
   push; its title, body, and draft or ready state are not changed. With `--manual`, ask for a
   ready-for-review pull request in your delivery request to skip the draft; an automatic delivery
   is always a draft. If draft creation fails, StartBuilding stops after the push and gives you the
   exact `gh pr create` command to run.

If a plan changes, its approval is invalidated. If review finds changes outside the approved scope,
the workflow stops for human direction instead of silently expanding it.

Every agent writes plainly and omits needless words. Planners, implementers, and reviewers prefer
the simplest change that works. Implementers use TDD red/green when it fits, such as proving a bug
fix. Implementers, reviewers, and coordinators show the evidence behind any claim that something
works.

## Modes and escalation

`deliver`, `pr-review`, and `pr-resolve` are autonomous by default. A run stops only when an
escalation rule fires. Start the arguments with `--manual` (it must be the first word) to get the
gated flow: `/startbuilding:deliver --manual <request>` stops at plan review and at delivery
confirmation. To make a repository manual by default, set `"mode": "manual"` in
`.startbuilding/project.json`. Precedence is `--manual`, then that setting, then autonomous. Runs
started before 0.8.0 resume as manual.

An autonomous run stops and asks you when any of these is true:

- The answer has to come from you: a product decision, a credential, or a fact the repository
  cannot show.
- It touches a critical area: a path matching `criticalPaths` in `.startbuilding/project.json`, or
  authentication, authorization, money, secrets, or deleting or exposing user data.
- It is hard to undo: migrations, deleting data, public API changes, publishing, or infrastructure.
- It weakens an existing test, lint rule, or CI job.
- A real design choice remains that the repository does not settle.
- The request or the inputs conflict.
- Unrelated uncommitted work overlaps the paths the plan needs.
- A repair does not make progress: the same finding returns, or a check stays red after a repair.
- It introduces a mechanism the repository has no precedent for, such as a new dependency or layer.
- Skill-specific rules: `deliver` also stops when no checkable goal can be derived. `pr-review`
  stops on an exploitable security finding in a public or internal repository, or when the pull
  request head moves twice. `pr-resolve` stops on an unclear or out-of-scope request, pushback on a
  reviewer who requested changes, a question only the author can answer, or an implementation that
  changes paths outside its plan.

Size alone never stops a run. `pr-review` posts at most the top 10 findings by severity.

Every autonomous run ends with an outcome block, also written to `outcome.md` in the run directory:

```text
Outcome: delivered | needs-you | blocked
Run: .startbuilding/runs/<work-id>/
PR: <url or none>
Needs you: <one-line question>
Rules: <ids>
Recommendation: <what a bare "ok" picks>
Config: <where the settings came from>
```

A `needs-you` run waits at the matching manual gate, so a plain reply resumes it. Answering a
plan-stage stop returns the run to autonomous mode; any other stop keeps the run manual. A run stops
at most once per rule: once you approve a plan at a plan-stage stop, the same rule does not stop
the run again before delivery unless the work reaches paths or changes that plan did not include. A
revised plan that fires a rule stops again. Decisions an autonomous run makes on its own are logged
in `decisions.md`, and a new pull request body summarizes them under `## Decisions`.
UI changes that tests cannot fully verify add a `## Check visually` section to the pull request.

At intake, a value in the request or its issue that looks like a secret, such as a signed image URL,
is replaced with `[omitted: possible secret value]` and the rest of the text is kept. The run names
each omission in its final message, so you can rotate a credential if needed. It stops to ask only
when the work depends on the omitted material, or when the secret cannot be separated from the text.

## How research works

StartBuilding also coordinates a separate, read-only research graph with four roles:

- The **Research Coordinator** owns workflow state and delegates each stage. It is the only role
  that writes `.startbuilding/runs/` artifacts for a research run.
- The **Researcher** gathers evidence and documents findings, from the repository and from external
  documentation on the web. It cites every source. It cannot edit files or run commands.
- The **Skeptic** adversarially critiques the findings, challenging assumptions and surfacing risks
  and evidence gaps. It can fetch the cited external sources to verify them rather than trusting
  them. It cannot edit files or run commands.
- The **Merger** synthesizes the findings and critique into a structured recommendation. It cannot
  edit files or run commands.

The research workflow is:

```text
intake -> researching -> critiquing -> synthesizing -> recommendation_review -> researching | completed
```

Each run is stored locally under:

```text
.startbuilding/runs/<work-id>/
|-- request.md
|-- findings.md
|-- critique.md
|-- recommendation.md
`-- state.json
```

A value in the request or a specialist's result that looks like a secret, such as a signed URL, is
replaced with `[omitted: possible secret value]` and named when the recommendation is presented. A
secret that cannot be separated from its text still stops the run.

StartBuilding stops at `recommendation_review` and presents the recommendation. Continuing to
`completed` or back to `researching` requires a later explicit human response.

## How PR review works

StartBuilding also coordinates a separate `pr-review` graph with three roles, scoped to the pull
request matching your currently checked-out branch:

- The **PR Review Coordinator** owns workflow state and delegates each stage.
- The **Reviewer** reads the pull request's diff and its existing comments, and reports findings
  the way a principal engineer would, dropping anything that substantively repeats a comment
  already on the PR. It cannot edit files or post anything.
- The **Commenter** posts only the approved findings, as a single pull-request review
  with `event: COMMENT`. It cannot approve or request changes on the PR, merge it, close it, or
  edit its title, description, or labels.

At intake, PR review keeps a committed example or template of an environment file, such as
`.env.example`, in the saved diff and checks it for secrets like any other file. A secret value
or environment-file contents, such as a runtime `.env`, in the diff still stops intake with a
blocker. In a comment, a value that looks like a secret, such as a signed image URL, is replaced
with `[omitted: possible secret value]` and the rest of the comment is kept. The run names each
such comment in its final message, so you can rotate a credential if needed. A comment whose secret
cannot be separated from its text still stops intake.

The PR review workflow is:

```text
intake -> reviewing -> findings_review -> posting -> posted | posting_blocked
                                        -> reviewing (revise findings)
```

With `--manual`, StartBuilding stops at `findings_review` and asks which findings to post. By
default it posts at most the top 10 findings on its own, and stops with a `needs-you` outcome
instead when an escalation rule fires. Before posting, it re-checks the pull request's head commit
against the one the findings were produced against. In manual mode it blocks instead of posting
against a diff that has since moved. By default it re-reviews once automatically on the first
move, and stops if the head moves again.

Every finding gets one severity. The levels answer one question: can the pull request merge while
the finding stays open?

| Severity | Blocks merging | Meaning |
| --- | --- | --- |
| `high` | yes | Merging would break something: a main-path bug, data loss, a security hole, a broken build or check, or a regression |
| `medium` | yes | A real defect or gap that belongs in this PR: an edge-case or error-path bug, missing tests for changed behavior, or a design problem that is costly to change later |
| `low` | no | A real improvement that is safe to merge without and can follow later |
| `nit` | no | Style, naming, wording, or preference, with no effect on behavior |

Each posted comment starts with its level, such as `**medium (blocking):**`. The Reviewer also
checks the PR's unresolved existing comments, including findings in earlier review bodies, and
counts each one whose concern the current diff still has, with a severity of its own, without
posting it again. The outcome block of a
`pr-review` run then has two more lines after `PR:`:

```text
Verdict: ready to merge | changes needed | none
Findings: <n> high, <n> medium, <n> low, <n> nit; <n> still-open blocking | none
```

The verdict is `ready to merge` when no new finding and no still-open comment is `high` or
`medium`. It judges the diff and its comments only. CI checks, merge conflicts, and required
approvals are not part of it, and a verdict never approves or marks the PR ready. A `changes
needed` verdict is not a stop: the run still posts and ends `delivered`. An orchestrator that loops
review and resolve rounds can read the verdict to decide when to stop. The lines read `none` when
the run has no verdict, such as before a findings artifact exists or after a failed verdict check.
The posted review body starts with the same `Verdict:` and `Findings:` lines. The counts cover the
whole findings artifact, including findings that the 10-finding cap or a manual approval leaves
unposted.

Each run is stored locally under a work ID derived from the pull request number. A later run on
the same pull request gets the next free numeric suffix, such as `pr-<number>-review-2`:

```text
.startbuilding/runs/pr-<number>-review/
|-- request.md
|-- config.json
|-- escalation.md
|-- findings.md
|-- decisions.md
|-- outcome.md
|-- posted.md
`-- state.json
```

## How PR resolve works

StartBuilding also coordinates a `pr-resolve` graph with four roles, scoped the same way as
`pr-review` but aimed at addressing feedback instead of producing it:

- The **PR Resolve Coordinator** owns workflow state and delegates each stage.
- The **Planner** catalogs every comment on the pull request, including findings that appear only
  in a review's top-level body, numbers it, assigns a category and a recommendation (fix now,
  reply-only, or no action), and writes an implementation plan for the "fix now" items, in one
  commit group by default. It cannot edit files or run commands.
- The **Implementer** applies an approved plan and runs focused validation. It cannot commit, push,
  or reply to comments.
- The **Committer** commits the plan (one commit, unless the plan has groups that share no
  files), pushes once, and replies to each catalogued comment: no reply for a pure observation or
  compliment, a reply naming the commit that addressed a fix, or a reply with the plan's reasoning
  when no change was needed.

The PR resolve workflow is:

```text
intake -> cataloging -> plan_review -> implementation
       -> implementation_blocked | delivery
       -> delivered | delivery_blocked
```

With `--manual`, StartBuilding stops at `plan_review` and asks you to approve the catalog and plan.
By default it approves automatically when every escalation rule is clear. There is no
independent-review stage here: implementation goes directly to delivery once the plan is approved
(in manual mode, in a later turn).

At intake, PR resolve keeps a committed example or template of an environment file, such as
`.env.example`, in the saved diff and checks it for secrets like any other file. A secret value
or environment-file contents, such as a runtime `.env`, in the diff still stops intake with a
blocker. In a comment, a value that looks like a secret, such as a signed image URL, is replaced
with `[omitted: possible secret value]` and the rest of the comment is kept. The run names each
such comment in its final message, so you can rotate a credential if needed. A comment whose secret
cannot be separated from its text still stops intake.

Each run is stored locally under a work ID derived from the pull request number. A later run on
the same pull request gets the next free numeric suffix, such as `pr-<number>-resolve-2`:

```text
.startbuilding/runs/pr-<number>-resolve/
|-- request.md
|-- config.json
|-- escalation.md
|-- plan.md
|-- decisions.md
|-- outcome.md
|-- implementation.md
|-- delivery.md
`-- state.json
```

## How repo PR status works

StartBuilding also coordinates a read-only `repo-pr-status` graph with two roles, scoped to the
GitHub repository of your current working directory or a user-named `owner/name`. If the agent is
not inside a single Git repository with a GitHub remote, such as in a multi-root workspace,
StartBuilding asks you for the target `owner/name` instead of guessing.

- The **Repo PR Status Coordinator** owns workflow state, collects open pull request data with
  read-only `gh` calls, and delegates classification.
- The **Analyst** applies the status rules to the collected snapshot and writes the report. It
  cannot edit files, run commands, or reach the network.

The repo PR status workflow is:

```text
intake -> collecting -> classifying -> reported | collection_blocked
reported -> classifying (explicit reclassify request)
```

Each pull request gets exactly one status, checked in this order: `possibly-obsolete`, `stale`,
`draft`, `blocked`, `waiting-on-author`, `ready-to-merge`, `needs-review`, and `unclassified`.
`blocked` covers pull requests whose next step belongs to neither the author nor reviewers: an
external dependency, CI still running on an approved pull request, or an unmet branch protection
requirement that `gh` cannot identify. Each pull request also gets every matching reason tag, such
as `changes-requested`, `ci-failing`, `merge-conflict`, `awaiting-author-reply`, `first-review`,
`inactive`, or `linked-issues-closed`. `stale` means nobody has acted for a while
(30 days by default); `possibly-obsolete` means there is evidence the change is no longer needed,
or it has been inactive for 90 days. Thresholds and label lists can be overridden in
`.startbuilding/repo-pr-status.json` when run from the target repository's checkout, or in the
request.

There is no approval gate, because nothing is posted, labeled, or closed. You can ask to reclassify
an existing run with different thresholds; that reuses the same snapshot and writes a suffixed
report. Each run is stored locally under a timestamped work ID; outside a Git checkout, runs are
stored under the current directory:

```text
.startbuilding/runs/repo-pr-status-<YYYYMMDD>-<HHMMSS>/
|-- request.md
|-- config.json
|-- rules.md
|-- snapshot.json
|-- report.md
`-- state.json
```

## Durable workflow state

Each run is stored locally under:

```text
.startbuilding/runs/<work-id>/
|-- request.md
|-- config.json
|-- issue.md
|-- escalation.md
|-- plan.md
|-- decisions.md
|-- implementation.md
|-- review.md
|-- delivery.md
|-- outcome.md
`-- state.json
```

These artifacts make the workflow reviewable and resumable across chat sessions. Plan approval
records the current plan artifact and whether you or the Coordinator (`auto`) approved it. A
revision creates a new artifact and requires fresh approval; delivery confirmation is not stored as
a formal approval. Run artifacts are transient by default.
Whether to ignore `.startbuilding/runs/` or commit it as workflow evidence is your choice;
StartBuilding never stages run artifacts during delivery.

Specialists run on the model your client chooses unless the Coordinator picks a smaller one.
Each skill assigns every specialist a tier: `host` keeps the session's model for planning, review,
and critique; `standard` and `light` ask for a mid-size or the smallest capable model for
implementation, evidence gathering, classification, and mechanical delivery. The Coordinator
passes a model only when its delegation tool accepts one and lists a fitting model, never picks
one more capable than the session's own, and otherwise leaves the client's default in place. Ask
for the host model in a run to keep every specialist on it.

StartBuilding follows the target repository's instructions. An optional
`.startbuilding/project.json` can define validation commands, protected paths, critical paths, the
branch prefix, and the default mode, but no initialization step is required. StartBuilding never
creates the file for you. Each `deliver`, `pr-review`, and `pr-resolve` run writes the settings it
used to `config.json` in its run directory, marking which came from the file and which are
defaults; copy it to `.startbuilding/project.json` to customize them.

## Requirements

- Git and a Git repository for the target project.
- One supported host: VS Code with GitHub Copilot, GitHub Copilot CLI, or Claude Code.
- GitHub CLI (`gh`) authenticated with permission to push and create pull requests when using the
  final `deliver` delivery stage. Planning, implementation, and review do not require `gh`.
- For `pr-review` and `pr-resolve`, `gh` authenticated with permission to read and comment on pull
  requests is required from the start, since both skills begin by resolving the pull request for
  your current branch.
- For `repo-pr-status`, `gh` authenticated with read access to the target repository's pull
  requests.

## Install

### VS Code

Agent plugins are currently a Preview feature in VS Code. Enable `chat.plugins.enabled` and the
Agent Host, select the Copilot harness, then install StartBuilding through Copilot CLI:

```sh
copilot plugin install mpalmerlee/startbuilding
```

Reload VS Code and confirm that StartBuilding appears under **Agent Plugins - Installed**. VS Code
automatically discovers plugins installed under Copilot CLI's plugin directory.

You can enable, disable, update, or uninstall the plugin from the Agent Plugins view.

### GitHub Copilot CLI

Install directly from GitHub:

```sh
copilot plugin install mpalmerlee/startbuilding
```

Manage the installation with:

```sh
copilot plugin list
copilot plugin update startbuilding
copilot plugin disable startbuilding
copilot plugin enable startbuilding
copilot plugin uninstall startbuilding
```

VS Code also discovers plugins installed by Copilot CLI.

### Claude Code

Add the repository's plugin catalog, then install StartBuilding:

```sh
claude plugin marketplace add mpalmerlee/startbuilding
claude plugin install startbuilding@startbuilding
```

Manage the installation with:

```sh
claude plugin list
claude plugin update startbuilding@startbuilding
claude plugin disable startbuilding@startbuilding
claude plugin enable startbuilding@startbuilding
claude plugin uninstall startbuilding@startbuilding
```

## Use

StartBuilding skills are meant to run only from their `/startbuilding:<skill>` slash command. Each
skill sets `disable-model-invocation: true`, which Claude Code and VS Code document as preventing
the agent from loading the skill on its own. In other clients, including Copilot CLI, the skill
descriptions also tell the agent to use a skill only on explicit invocation. Coordinator agents
have no such frontmatter flag, so their descriptions only discourage automatic use.

Open a supported coding-agent chat in the repository you want to change and invoke the delivery
skill with a focused work request:

```text
/startbuilding:deliver Add rate limiting to the public login endpoint and cover it with tests
```

StartBuilding creates the run artifacts, delegates planning, and carries the change through review
to a draft pull request, stopping only if an escalation rule needs you. To approve the plan and
delivery yourself, start the arguments with `--manual`:

```text
/startbuilding:deliver --manual Add rate limiting to the public login endpoint and cover it with tests
```

StartBuilding then stops with the plan ready for your review. Continue in the same conversation
with explicit approval or requested revisions. If the agent does not continue the run, re-invoke the
slash command with the run directory, as shown below.

To resume in a later session, name the run directory and the action you want taken:

```text
/startbuilding:deliver Resume .startbuilding/runs/login-rate-limit and approve the current plan
```

When more than one unfinished run exists, StartBuilding asks you to select one rather than guessing.

Invoke the research skill with a focused investigation request:

```text
/startbuilding:research Investigate whether we should replace polling with webhooks for order status updates
```

StartBuilding creates the run artifacts, delegates evidence gathering, critique, and synthesis, and
stops with the recommendation ready for your review.

Check out the branch for an already open pull request, then invoke the PR review skill:

```text
/startbuilding:pr-review
```

StartBuilding resolves the pull request for your branch, delegates the diff review, and posts the
findings as one review. With `--manual`, it stops with findings ready for your approval before
posting anything.

Check out the branch for an already open pull request, then invoke the PR resolve skill to address
its feedback:

```text
/startbuilding:pr-resolve
```

StartBuilding catalogs every comment on the pull request, delegates planning, and carries the fixes
through to replies. With `--manual`, it stops with the catalog and plan ready for your review before
implementing anything.

Invoke the repo PR status skill from the repository you want a report on:

```text
/startbuilding:repo-pr-status
```

StartBuilding collects every open pull request with read-only `gh` calls, delegates classification,
and stops with the report ready.

## Safety boundaries

- Plan approval is never inferred from silence, an agent message, or approval from another run.
  Automatic approval exists only in autonomous mode, with every escalation rule clear.
- With `--manual`, a favorable automated review does not trigger delivery without an explicit user
  request. Autonomous delivery is always a draft pull request or a push.
- Planning and review are read-only roles enforced through host-native tool restrictions.
- Implementation never commits or pushes.
- Delivery never edits source files and stages only reviewed implementation paths.
- StartBuilding refuses to implement when plan approval names a different current plan or to deliver
  from the default branch.
- `.startbuilding/runs/`, environment files, credentials, protected paths, and unrelated changes are
  excluded from delivery.
- Existing user changes are preserved and reported when they prevent safe continuation.
- `pr-review` and `pr-resolve` require an open pull request for the current branch and never guess
  a different one.
- `pr-review` findings approval and `pr-resolve` plan approval are never inferred from silence, and
  neither skill posts, comments, or replies before that approval. In autonomous mode the approval
  is automatic and only when every escalation rule is clear.
- Neither skill can approve or request changes on a pull request, merge it, close it, or edit its
  title, description, or labels - only plain comments and replies are ever posted.
- `pr-review` re-checks the pull request's head commit immediately before posting. It blocks
  instead of posting against a diff that has since moved, except that by default it re-reviews
  once automatically on the first move and stops if the head moves again.
- Both skills track which comments they have already posted or replied to, so a resumed run never
  double-posts.
- Commits, pull requests, reviews, and comments that StartBuilding writes carry no AI attribution
  trailer or "Generated with" footer, in every supported client. A line added afterward by a Git
  hook or client setting is never amended away.
- `repo-pr-status` never makes a mutating `gh` call: no comments, reviews, labels, edits, closes,
  or merges.

## Known limitations

- **Editing a file StartBuilding is also changing, while a run is in progress.** The `deliver` and
  `pr-resolve` Committers stage each approved path with `git add -- <path>`, which stages that
  file's entire current diff, not only the hunks the approved plan produced. If you edit the same
  file StartBuilding is changing before it delivers, your edit can be staged and committed
  alongside the approved change instead of staying out of it; inspecting the staged diff does not
  catch this, since an approved hunk and an unrelated hunk in the same file look identical once
  staged. The practical mitigation today is procedural: avoid editing a file a run is actively
  working on until it delivers. See [Known limitations](docs/architecture.md#known-limitations) in
  the architecture doc for the design tradeoff and the fix under consideration.
- **The Coordinator's tool access is broader than its role.** Every Coordinator (`deliver`,
  `research`, `pr-review`, `pr-resolve`, `repo-pr-status`) carries `Write`, `Edit`, and `Bash`
  alongside its `Agent` allowlist, because orchestration legitimately needs to write run artifacts
  and run precondition checks like `git status` or `gh auth status`. Nothing at the
  tool-restriction layer stops the Coordinator from also using those same tools to edit source,
  commit, push, or post PR comments itself instead of delegating to the specialist whose role that
  is - only its instructions say not to. See
  [Known limitations](docs/architecture.md#known-limitations) in the architecture doc for more
  detail.

StartBuilding deliberately keeps orchestration local and visible. The repository remains the source
of truth for architecture and validation, Git remains the source of truth for changes, and the
developer remains the authority over what the escalation rules and `--manual` leave to them.
