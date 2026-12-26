# Architecture

## Product boundary

StartBuilding is a framework for agentic graphs that are autonomous by default, with explicit human
gates on request (`--manual`) and whenever an escalation rule fires. The coding-agent host supplies
model execution and tools, the target repository supplies architecture and validation policy, Git
supplies isolation and source history, and local files supply resumable workflow state. The
`deliver` graph applies this framework to software changes; the `research` graph applies it to
investigation and recommendation; the `pr-review` and `pr-resolve` graphs apply it to an already
open pull request, using `gh` as the interface to GitHub; the `repo-pr-status` graph applies it to a
read-only status report of every open pull request in a repository.

StartBuilding does not provide a queue, background worker, database, scheduler, multi-user approval
system, remote execution service, or project-management UI.

## Modes and escalation

`deliver`, `pr-review`, and `pr-resolve` run in one of two modes. The mode is `manual` when the
first token of the skill arguments is exactly `--manual`, or when `mode` in
`.startbuilding/project.json` is `manual`. Otherwise it is `autonomous`. Precedence is `--manual`,
then config, then the default; nothing else lowers the mode.

- An autonomous run stops only when an escalation rule in the skill's `references/escalation.md`
  fires. The stop writes a `needs-you` outcome and leaves the run at the matching manual gate, so
  the run is then manual.
- Answering a stop at `plan_review` returns the run to autonomous mode. This deliberately relaxes
  one-way escalation for plan-stage questions: the user's answer settles the question, and the
  later gates still apply.
- A run stops at most once per rule. A rule the user answered at `plan_review` stays in
  `mode.rules`. It does not stop the delivery gate again for a plan the user approved, unless the
  changed paths reach a path that plan did not list or the Reviewer's (or Implementer's) evidence
  describes a change it did not contain. A revised plan that fires any rule stops again. Run
  history showed the second stop before delivery repeated the same question without new
  information. Automatic delivery is still only a draft pull request or a push.
- Every other stop (a repair stop, a delivery stop, a findings or posting stop) keeps the run
  manual, and the user's answer is the manual action for that gate. Manual modes set by the flag,
  config, or a pre-0.8.0 run never return to autonomous.
- Each skill copies its escalation rules into the run, so read-only specialists read the run's copy.
  The shared core block is byte-identical in the three skills and checked by the static validator.
- Each run writes `config.json` with the effective settings and where each came from. StartBuilding
  never creates `.startbuilding/project.json`; the snapshot can be copied into place.

## Plugin layout

```text
plugin.json                         Copilot and VS Code manifest
.plugin/plugin.json                 VS Code precedence manifest
.claude-plugin/plugin.json          Claude Code manifest
.claude-plugin/marketplace.json     Self-hosted Claude catalog
skills/deliver/                     Shared workflow and artifact contract
skills/research/                    Shared research workflow and artifact contract
skills/pr-review/                   Shared PR review workflow and artifact contract
skills/pr-resolve/                  Shared PR feedback resolution workflow and artifact contract
skills/repo-pr-status/              Shared repository PR status workflow, rules, and artifact contract
agents/                             Shared cross-client agent definitions
scripts/validate.sh                 Static validation entry point
```

The manifests share the stable `startbuilding` identity and `skills/` and `agents/` trees. Copilot
manifests explicitly select `agents/`; the metadata-only Claude manifest relies on conventional
component discovery. Each shared `.agent.md` allowlist contains Copilot aliases and Claude-native
tool names. Each host ignores unsupported names and retains its native least-privilege tools.

## Components

The `deliver` skill is the canonical user entry point. It runs in the parent context, owns run
artifacts, selects the next state transition, and invokes one specialist at a time.

| Role | Responsibility | Copilot tools | Claude tools |
| --- | --- | --- | --- |
| Coordinator | State and delegation | read, search, edit, execute, agent | Read, Glob, Grep, Write, Edit, Bash, Agent allowlist |
| Planner | Repository research and plan | read, search | Read, Glob, Grep |
| Implementer | Approved edits and validation | read, search, edit, execute | Read, Glob, Grep, Edit, Write, Bash |
| Reviewer | Independent diff review | read, search, execute | Read, Glob, Grep, Bash |
| Committer | Staging, commit, push, and PR | read, execute | Read, Glob, Grep, Bash |

The Coordinator is also available as an explicit agent entry point. Specialists are hidden from the
normal Copilot picker but remain model-invocable. Hosts register plugin agents under different
names. VS Code Local uses the bare name, such as `startbuilding-implementer`. Claude Code, Copilot
CLI, and the VS Code Copilot harness use the plugin-scoped name, such as
`startbuilding:startbuilding-implementer`. Each skill resolves its specialists with one rule: use
the scoped form when the delegation tool lists it; otherwise, only when the tool lists no
`startbuilding:`-scoped agent, the exact bare name; otherwise stop with a blocker. Each
Coordinator's `agents:` list names both forms of only its own specialists, so whichever form a host
matches, the Coordinator reaches only its own graph.

Agent files set no `model:` key, because Claude Code takes aliases such as `sonnet` while Copilot
takes its own model names, and one shared file cannot name both. Each skill instead gives every
specialist a model tier (`host`, `standard`, or `light`), and the Coordinator chooses a model at
delegation time from the values its delegation tool lists. Where the tool has no model parameter,
specialists inherit the client's default, as before.

## Research components

The `research` skill is a second, independent graph. It runs in the parent context, owns its own
run artifacts, and invokes one read-only specialist at a time.

| Role | Responsibility | Copilot tools | Claude tools |
| --- | --- | --- | --- |
| Research Coordinator | State and delegation | read, search, edit, execute, agent | Read, Glob, Grep, Write, Edit, Bash, Agent allowlist |
| Researcher | Evidence gathering | read, search, fetch | Read, Glob, Grep, WebSearch, WebFetch |
| Skeptic | Adversarial critique | read, search, fetch | Read, Glob, Grep, WebSearch, WebFetch |
| Merger | Recommendation synthesis | read, search | Read, Glob, Grep |

Every research specialist is read-only in both vocabularies: none can edit files or run commands.
The Researcher and Skeptic additionally reach the network, because much of the documentation a
research question depends on lives outside the repository. The Researcher fetches primary sources
and cites them; the Skeptic verifies those citations instead of trusting them. Copilot supplies
`fetch` but no built-in web search, so that host retrieves URLs without the search step. The Merger
stays local and reasons only over the persisted findings and critique. The Research Coordinator's
`Agent` allowlist names only the research specialists, keeping the two graphs isolated. Both skills share
the same manifests, static validator, and `.startbuilding/runs/` artifact conventions.

## PR review components

The `pr-review` skill is a third, independent graph. It runs in the parent context, owns its own
run artifacts derived from the pull request number for the current branch, and invokes one
specialist at a time.

| Role | Responsibility | Copilot tools | Claude tools |
| --- | --- | --- | --- |
| PR Review Coordinator | State, delegation, and diff/comment fetching at intake | read, search, edit, execute, agent | Read, Glob, Grep, Write, Edit, Bash, Agent allowlist |
| Reviewer | Diff review with a severity per finding, dedup against existing comments, still-open check, verdict | read, search | Read, Glob, Grep |
| Commenter | Posts approved comments with `gh` | read, execute | Read, Glob, Grep, Bash |

The Reviewer has no `Bash` or edit access at all: the Coordinator fetches the pull request diff and
the existing-comment snapshot during intake and persists them as plain files, and the Reviewer only
reads those files. This closes a gap an earlier draft had - giving the Reviewer raw `Bash` to fetch
`gh`/`git diff` itself, restricted only by a prose instruction, while it processes untrusted
external content (arbitrary PR comment bodies). Only the Commenter may take a mutating action, and
only after an approval that names which findings to post: explicit human approval in manual
mode, or an automatic approval in autonomous mode when every escalation rule is clear. The
Commenter never submits an `APPROVE` or `REQUEST_CHANGES` review event, so `pr-review` can never
change a pull request's approval state.

The Reviewer rates each finding `high`, `medium`, `low`, or `nit`, where `high` and `medium` block
merging. Because dedup drops any finding that repeats an existing comment, a concern raised in an
earlier round and replied to without a fix would otherwise vanish from the next review. So the
Reviewer also lists unresolved existing comments whose concern the diff still has, and they count
toward the verdict. The Coordinator recounts the severities itself and writes the verdict (`ready to
merge` or `changes needed`) into `state.json`, the outcome block, and the posted review. That makes
the verdict something an external orchestrator can read, without parsing the findings. The verdict
is a review judgment, not a merge gate: it ignores CI, conflicts, and approvals, and it never fires
an escalation rule.

## PR resolve components

The `pr-resolve` skill is a fourth, independent graph, structured like `deliver` but scoped to an
already open pull request's feedback instead of a fresh work request.

| Role | Responsibility | Copilot tools | Claude tools |
| --- | --- | --- | --- |
| PR Resolve Coordinator | State, delegation, and diff/comment fetching at intake | read, search, edit, execute, agent | Read, Glob, Grep, Write, Edit, Bash, Agent allowlist |
| Planner | Catalogs every PR comment, categorizes it, and plans fixes | read, search | Read, Glob, Grep |
| Implementer | Approved edits and validation | read, search, edit, execute | Read, Glob, Grep, Edit, Write, Bash |
| Committer | Grouped commits, push, and PR replies | read, execute | Read, Glob, Grep, Bash |

Like the Reviewer, the Planner has no `Bash` or edit access at all: the Coordinator fetches the
pull request diff and every existing comment during intake and persists them as plain files, and
the Planner only reads those files.

`pr-resolve` deliberately has no independent-review role: the plan-approval gate (a human in manual
mode, the escalation rules in autonomous mode) is the only gate before implementation, and the
Committer delivers directly after implementation. In autonomous mode the Coordinator re-checks the
changed paths and the Implementer's `## Escalation` before the Committer runs. Each
catalogued comment gets exactly one resolution recorded in the plan (fix now, reply-only, or no
action), and the Committer's replies must match: a commit reference for a fix, the plan's recorded
reasoning for an explicit no-fix decision, or no reply at all for a pure observation.

Both `pr-review` and `pr-resolve` are isolated from `deliver` and `research` and from each other,
following the same isolation principle as the research graph: each Coordinator's `Agent` allowlist
names only its own graph's specialists, so a mutating role from one graph can never be invoked as a
delegate of another.

## Repo PR status components

The `repo-pr-status` skill is a fifth, independent graph. It targets the GitHub repository of the
current working directory or a user-named `owner/name`, asks for `owner/name` when the context is
not a single repository, and reports on every open pull request without changing anything on GitHub.

| Role | Responsibility | Copilot tools | Claude tools |
| --- | --- | --- | --- |
| Repo PR Status Coordinator | State, delegation, and read-only `gh` collection | read, search, edit, execute, agent | Read, Glob, Grep, Write, Edit, Bash, Agent allowlist |
| Analyst | Applies the status and tag rules to the persisted snapshot and writes the report | read, search | Read, Glob, Grep |

Only the Coordinator has `execute`. A separate collector agent with `Bash` would add no
least-privilege benefit, since neither client can restrict `Bash` to read-only `gh` subcommands and
the Coordinator already has unrestricted `Bash`. The Analyst reads untrusted pull request text, so
it has no shell, edit, or network access and reads only the persisted `snapshot.json`,
`config.json`, and `rules.md`. The rules are applied by the model rather than shipped code; copying
the rules and resolved thresholds into the run and using the snapshot time as "now" keep runs
reproducible.

This graph has no human gate, because nothing is mutated: it stops at `reported`. Read-only GitHub
access is an instruction for the Coordinator, which names every forbidden `gh` form, would use
REST `gh api` only with an explicit `-X GET` (none is used), and sends GraphQL only as `query`
operations with variables.

## State machine

```text
planning
  -> plan_review
  -> implementation
  -> implementation_blocked | automated_review
  -> changes_requested | delivery_confirmation
  -> delivered | delivery_blocked
```

In manual mode, the transition out of `plan_review` requires explicit user approval of the current
plan, and the transition out of `delivery_confirmation` requires a later explicit delivery request.
The turn that creates either the plan or review stops before the gated work. In autonomous mode,
the Coordinator records an automatic approval and delivers a draft only when every escalation rule
is clear, repairing review findings for at most 2 rounds.

Plan approval records the current plan artifact, UTC time, who approved (`user` or `auto`), and the
short approval text or the basis. Plans are never overwritten; a revision creates a suffixed
artifact and changes `currentPlan`, invalidating prior approval. Delivery confirmation is an action
request and is not stored as an approval record.

The `research` graph uses its own, independent state machine:

```text
intake
  -> researching
  -> critiquing
  -> synthesizing
  -> recommendation_review
  -> researching | completed
```

The transition out of `recommendation_review` requires an explicit human response. Revision returns
to the specific stage that needs to repeat rather than restarting the whole run.

The `pr-review` graph uses its own, independent state machine:

```text
intake
  -> reviewing
  -> findings_review
  -> posting
  -> posted | posting_blocked
  -> reviewing (revise findings)
```

In manual mode, the transition out of `findings_review` requires an explicit human approval naming
which findings to post. In autonomous mode, the Coordinator approves at most the top 10 findings
automatically when every escalation rule is clear, and otherwise stops with `needs-you`. Before
posting, the workflow re-checks the pull request's head SHA against the SHA
recorded when the findings were produced, and stops instead of posting against a moved head.

The `pr-resolve` graph uses its own, independent state machine:

```text
intake
  -> cataloging
  -> plan_review
  -> implementation
  -> implementation_blocked | delivery
  -> delivered | delivery_blocked
```

In manual mode, the transition out of `plan_review` requires explicit human approval of the current
plan, recorded the same way as `deliver`'s plan approval; in autonomous mode it is an automatic
approval when every escalation rule is clear. There is no independent-review stage: implementation
transitions directly to delivery (in manual mode, in a later turn), which both delivers the
approved changes and replies to the pull request's comments.

The `repo-pr-status` graph uses its own, independent state machine:

```text
intake
  -> collecting
  -> classifying
  -> reported | collection_blocked
reported -> classifying (explicit reclassify request)
```

There is no approval gate. A reclassify request reuses the same snapshot with changed thresholds and
writes a suffixed report; fresh data always means a new run.

## Delivery scope

The Implementer reports repository-relative `implementationPaths`. The Reviewer examines the whole
working-tree diff and reports the subset of those paths it actually reviewed. The Committer stages
each reviewed implementation path explicitly and compares the staged diff with that scope. It
creates new pull requests as drafts unless the delivery request explicitly asks for a
ready-for-review pull request, and only pushes to an existing pull request, never editing its
title, body, or draft or ready state.

This design allows unrelated pre-existing changes to remain in the working tree without silently
including them in the pull request. Ambiguous, protected, secret-bearing, or unreviewed paths block
delivery.

`pr-resolve` applies the same staging discipline. Its plan has one commit group by default, and
more only when the groups share no files, so each path lands in exactly one commit. The Committer
stages each group's paths by name, checks the staged names, commits, and pushes once every group
has landed.

## Trust model

The primary controls are native tool allowlists, isolated specialist contexts, current-plan
approval (human in manual mode, escalation-gated in autonomous mode), draft-only automatic delivery,
explicit delivery confirmation in manual mode, and explicit Git path staging. Instructions reinforce
those controls but do not replace them.

`pr-review` and `pr-resolve` extend this model to GitHub mutation: both require `gh auth status` to
succeed before any mutating call, and both restrict every mutating agent to plain comments and
replies, never a review `APPROVE`/`REQUEST_CHANGES` event, a merge, a close, or an edit to the pull
request's title, description, or labels. `pr-review` additionally re-checks the pull request's head
SHA immediately before posting, so an inline comment can never be anchored to a diff position that
a later push has invalidated.

StartBuilding intentionally ships no hooks or executable plugin runtime. The only bundled
executable is a contributor-facing static validator. Target-repository commands run through the
host's normal permission model, and Git hooks are never bypassed.

Plugin components have the lowest precedence when a project or user defines the same agent or skill
ID. Testers must inspect component source paths so a stale customization cannot masquerade as the
installed plugin.

## Known limitations

Staging by path (`git add -- <path>`, used by the `deliver` and `pr-resolve` Committers) stages
that file's entire current diff, not only the hunks the approved plan or implementation produced.
If a file already has an unrelated, unstaged edit sitting in the working tree when StartBuilding
approves a change to that same file, `git add -- <path>` stages both together, and inspecting the
resulting staged diff does not distinguish an approved hunk from an unrelated one once they share a
file - both are just lines in the same staged diff.

This is not new to `pr-resolve`; `deliver`'s Committer has had the identical pattern since its
first release. It only became visible when `pr-resolve`'s commit-group staging drew review
attention to the same instruction.

The documented mitigation today is procedural, not technical: avoid editing a file while a run is
actively working on it. A fix under consideration is to record, before a run starts touching a
path, whether that path already has uncommitted changes, and block staging and delivery for any
path where that overlap exists, rather than attempting hunk-level patch surgery. Blocking matches
the existing pattern used for protected paths, secrets, and unreviewed paths (see "Delivery
scope" above) more closely than trying to separate hunks would, at the cost of being coarser:
it would also block a same-file edit that does not actually overlap the approved hunks.

Every Coordinator's native tool allowlist (`Write`, `Edit`, `Bash`, plus its `Agent` allowlist) is
broader than its role. It legitimately needs `Write`/`Edit` to create and update run artifacts and
`Bash` to run precondition checks such as `git status`, `git branch`, or `gh auth status`, but
those same tools are also enough to edit source, commit, push, or post PR comments directly - the
mutating actions that are supposed to belong only to a delegated specialist. "Own only
orchestration... never perform specialist work" (see each Coordinator's instructions) is an
enforced boundary for every *specialist* role, whose own tool list has no `Bash`/`Edit`/`Write` to
misuse, but for the Coordinator itself it is a prose instruction, not a tool restriction. The
same applies to the `repo-pr-status` Coordinator, whose read-only GitHub access is an instruction
rather than a tool restriction.

A real fix would mean either giving the Coordinator a narrower, artifact-only write mechanism plus
a read-only-shaped `Bash` for precondition checks (so it has no path to source edits or mutating
Git/`gh` commands at all), or accepting that the trust model relies on instruction-following at
this one layer, same as the current design. No specific replacement tool exists yet; this is
recorded as a known gap rather than a planned change.

## Versioning

Releases use semantic versioning. The version must match in all three plugin manifests and the
self-hosted catalog. Because clients cache explicit versions, every published behavior change
requires a version bump and changelog entry.
