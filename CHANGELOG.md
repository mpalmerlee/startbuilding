# Changelog

All notable changes to StartBuilding are documented in this file.

## 0.11.4 - 2026-12-31

### Fixed

- `deliver` intake no longer stops when an issue or the request holds a value that looks like a
  secret and can be isolated, such as a signed image URL in a ticket. As `pr-resolve` and
  `pr-review` have done since 0.11.2, it replaces the value with `[omitted: possible secret value]`,
  keeps the rest of the text, and names the omission in `decisions.md` and the final message. The
  Planner fires rule 1 only when the work depends on the omitted material, and the Committer leaves
  omissions out of the commit message and the pull request title and body. A secret that cannot be
  isolated still stops intake.
- `research` applies the same rule to its request and to specialist results. Before, it had no rule
  for text that held such a value. The Skeptic and Merger treat an omitted value as unavailable, not
  as a bad source.
- `repo-pr-status` now replaces only the secret-looking value when it can be isolated, not the whole
  body, so a signed image URL no longer hides a "superseded by" mention. The report lists affected
  pull requests under `## Data gaps`.

## 0.11.3 - 2026-12-28

### Fixed

- `pr-review` intake now follows `pageInfo.endCursor` for conversation `comments`, as it already
  did for `reviews`, `reviewThreads`, and each thread's `comments`. Before, a pull request with
  more than 100 conversation comments gave the Reviewer a cut-short snapshot with no error, so it
  could repeat a concern already raised or miss one still open (#22).

### Changed

- `./scripts/validate.sh` now fails on a Markdown prose line over 100 columns, and AGENTS.md asks
  contributors to rewrap the whole paragraph. Existing long lines were rewrapped. Frontmatter,
  fenced code, table rows, and a line that is only one long inline code span are exempt.

## 0.11.2 - 2026-12-28

### Fixed

- `pr-resolve` and `pr-review` intake no longer stops when a comment holds a value that looks like a
  secret and can be isolated, such as a signed URL in an image destination. Intake replaces the
  whole value with `[omitted: possible secret value]`, keeps the comment's identity, thread,
  surrounding text, and alt text unless it too looks like a secret, and adds an `Omitted:` line,
  judging the value by its shape and never by its hostname. The marker is in place before the value
  reaches any file, log, or message. `decisions.md` and the final message name each affected comment
  and its omission count, so a pasted credential can still be rotated. The `pr-resolve` Planner
  flags a request that depends on omitted material as a question for the author, and the `pr-review`
  Reviewer judges such a comment by the text that remains. A secret in the diff, or one intake
  cannot separate from a comment's text, still stops intake, and intake checks every comment first
  so that stop writes neither snapshot file. Before, a signed attachment in one comment blocked all
  of a pull request's unrelated feedback.

## 0.11.1 - 2026-12-28

### Fixed

- `pr-resolve` intake now fetches top-level review bodies with their review ID, URL, author, and
  state, and follows `pageInfo.endCursor` for conversation `comments`, `reviews`,
  `reviewThreads`, and each thread's `comments`.
  The Planner catalogs each finding found only in a review body as a `review-body` item, maps a
  body that restates threaded findings to those items, and skips empty bodies. The Committer
  replies to a `review-body` item with a new conversation comment that links the review. Before,
  a finding posted only in a review body, as `pr-review` does for findings with no diff line,
  could go unaddressed (#16).
  A later run treats a body-only finding as answered when a conversation comment links that
  review, quotes the finding, and names the fixing commit or the reason for no change, so it posts
  no duplicate reply. A comment that quotes the finding to press it again stays open.

## 0.11.0 - 2026-12-24

### Changed

- `pr-resolve` plans use one commit group by default, and more only when the groups share no
  files. The Committer's staging rules are shorter and say plainly that staging every planned path
  in one commit is expected.
- A run stops at most once per rule. Answering a plan-stage stop now returns the run to autonomous
  mode for every rule, including rules 2 and 3. At the delivery gate, the answered rules do not
  stop the run again unless the changed paths reach a path the approved plan did not list, or the
  Reviewer's or Implementer's evidence describes a change it did not contain. A revised plan that
  fires any rule stops at plan review again.
- Rule 8 is narrower: it fires when the same finding comes back or a check stays red after a
  repair. New findings in code a repair touched, or a new comment on code an earlier run wrote, no
  longer fire it. Rule 8 does not apply to `pr-review`.
- The Committers and the PR Commenter name their exact prerequisite checks, such as
  `gh auth status`, and report a failed push or post instead of pre-verifying permissions with
  extra API queries. A comment or review posted after intake does not block delivery or posting.
  A failed push reports the unpushed local commit. A failed reply ends `Status: blocked`.
- `scripts/validate.py` checks structure only: manifests, frontmatter, tool allowlists, links,
  specialist tables, the shared escalation core, and the exact `Status:` and `Verdict:` lines.
  It no longer matches prose sentences, but keeps short substring markers for safety boundaries
  (`--manual`, `gh pr ready`, `REQUEST_CHANGES`, `mutation`, `approvedBy`, attribution) and the
  specialist naming rule.

## 0.10.0 - 2026-12-24

### Changed

- Every agent has a short `## Practices` section: write plainly (Strunk & White, "Omit needless
  words"), prefer the simplest change that works, use TDD red/green when it fits, show the check
  behind a claim that something works, and find a failure's cause before trying another fix. Each
  agent gets only the practices that fit its role. These are guidelines, not new gates.

## 0.9.1 - 2026-12-22

### Fixed

- `pr-review` and `pr-resolve` no longer block intake on a committed example or template of an
  environment file, such as `.env.example`. It stays in the saved diff and is checked for secrets
  like any other file. Secret values and environment-file contents, such as a runtime `.env`,
  still block intake.

## 0.9.0 - 2026-12-21

### Changed

- `pr-review` rates every finding `high`, `medium`, `low`, or `nit`, ordered from `high` down.
  `high` and `medium` block merging; `low` and `nit` do not. Each posted comment starts with its
  level, such as `**medium (blocking):**`, and the 10-finding cap keeps the most severe.
- The `pr-review` Reviewer also lists unresolved existing comments whose concern the current diff
  still has, under `## Still-open existing comments`, with a severity each, and does not post them
  again. The check also covers findings in earlier top-level review bodies. Intake marks each
  review thread `resolved` or `unresolved`.
- `pr-review` ends with a verdict, `ready to merge` or `changes needed`, which the Coordinator
  recounts from the severities and records in `state.json` `verdict`. Its outcome block adds
  `Verdict:` and `Findings:` lines after `PR:`. The verdict ignores CI, conflicts, and approvals,
  never fires an escalation rule, and never approves the pull request. The posted review starts
  with the Coordinator's `Verdict:` and `Findings:` lines, also on a no-findings review. The lines
  read `Verdict: none` and `Findings: none` when the run has no verdict. The Coordinator recomputes
  the verdict for every findings artifact, and a verdict check that fails twice stops the run. The
  counts cover the whole findings artifact.
- `pr-review` intake fetches top-level review bodies and every page of reviews, review threads, and
  thread comments.
- `pr-review` `state.json` records `currentDiff` and `currentComments`, so a run resumed after a
  moved-head re-review reads the new head's diff and comments.
- `scripts/validate.py` checks the severity levels, the verdict sections, and the outcome lines.

## 0.8.0 - 2026-12-19

### Changed

- The default changes from gated to autonomous. `deliver`, `pr-review`, and `pr-resolve` now run to
  the end unless an escalation rule fires. Pass `--manual` as the first word of the arguments, or
  set `mode: manual` in `.startbuilding/project.json`, to keep the 0.7.2 behavior. Runs started
  before 0.8.0 resume as manual.
- Each skill gets `references/escalation.md`: a shared core of 9 rules (user-only answers, critical
  areas, hard-to-undo changes, weakened checks, real design choices, conflicts, overlap with
  uncommitted work, no progress, and new patterns without precedent) plus per-skill rules. Size
  alone never stops a run.
- Answering a plan-stage stop returns the run to autonomous mode, unless the stop was about a
  critical area or something hard to undo. Every other stop keeps the run manual.
- `deliver` repairs review findings automatically for at most 2 rounds, then stops if the review
  still requests changes. Automatic delivery is always a draft pull request or a push to the
  existing one, with `## Decisions` and `## Check visually` sections in a new pull request body.
  `pr-review` posts at most the top 10 findings.
- `pr-resolve` checks the changed paths (`P5`) and the Implementer's `## Escalation` before an
  autonomous delivery, and `P3` covers any non-"fix now" answer to a blocking reviewer.
  Autonomous `pr-review` with no findings posts one `COMMENT` review. A new pull request's
  `## Decisions` section summarizes `decisions.md` instead of copying it.
- Every run ends with an outcome (`delivered`, `needs-you`, or `blocked`) in `outcome.md`, logs its
  own decisions in `decisions.md`, and writes the settings it used to `config.json`. Plan approval
  records gain `approvedBy` and `basis`. StartBuilding never creates `.startbuilding/project.json`.
- `.startbuilding/project.json` gains `mode` and `criticalPaths`. `version` stays `1`.
- The `deliver` Planner writes `## Acceptance criteria` and `## Escalation`, and the Reviewer checks
  the diff against both. The `pr-review` and `pr-resolve` agents write `## Escalation`.
- `scripts/validate.py` checks that the three escalation cores are identical (with a negative
  self-check), and that each skill and Coordinator documents both modes and `config.json`.

## 0.7.2 - 2026-12-16

### Changed

- Commits, pull requests, reviews, and comments from the `deliver` Committer, the `pr-resolve`
  Committer, and the `pr-review` PR Commenter carry no AI attribution: no `Co-Authored-By` trailer
  naming a model, assistant, or tool, and no "Generated with" footer. The rule lives in the shared
  agent files, so it applies in VS Code, Copilot CLI, and Claude Code, and it overrides the host
  client's attribution instruction. A line still added by a Git hook or client setting is
  reported as a skipped action, never amended away, and does not block the run.
- The `deliver`, `pr-resolve`, and `pr-review` Coordinators no longer flag, correct, or redo
  their own run's delivered or posted work because of attribution lines, unless the user asks,
  an approved plan item, or a review finding calls for it. Since 0.6.3 a Committer on a smaller
  model could write a trailer naming its own model, and the Coordinator would then try to correct
  it.
- `scripts/validate.py` fails if any of those six agents loses or changes any part of its
  attribution rule.

## 0.7.1 - 2026-12-15

### Fixed

- `deliver` starts independent review again. The 0.6.3 status gate required the `deliver`
  Implementer to end `Status: ready for delivery`, but that Implementer ends
  `Status: ready for review`, so every finished implementation stopped as a malformed report. The
  `deliver` Coordinator now advances on `Status: ready for review`; `pr-resolve` still advances on
  `Status: ready for delivery`. The validator now requires each workflow to have exactly one
  implementation gate sentence and a `Status: blocked` branch. It checks that sentence, the
  Implementer's `End with exactly one of` list, and the `pr-resolve` Committer's precondition
  against one status, and it self-checks that a mismatched status fails.

## 0.7.0 - 2026-12-14

### Changed

- Every skill sets `disable-model-invocation: true`, so `deliver`, `research`, `pr-review`,
  `pr-resolve`, and `repo-pr-status` run from their `/startbuilding:<skill>` command in clients
  that honor the flag, and their descriptions remain the fallback elsewhere.
- Skill and Coordinator descriptions now say to use them only on explicit invocation, as a
  fallback for clients that do not enforce the frontmatter flag.
- `scripts/validate.py` fails if a skill re-enables model invocation, or if any skill or
  Coordinator description stops saying `Use only when the user explicitly invokes
  /startbuilding:<skill>`.
- `docs/testing.md` now has explicit-invocation and continuation client checks.

## 0.6.3 - 2026-12-07

### Fixed

- Every skill now separates two rules that one sentence had combined: it writes its required run
  artifacts locally under `.startbuilding/runs/<work-id>/` and never stages, commits, or pushes
  them; it never persists or stages credentials, tokens, environment-file contents, or secret
  values. The combined sentence also forbade persisting run artifacts, which stopped a Copilot
  `pr-review` run before intake.
- `pr-review` and `pr-resolve` stop with a blocker, without writing a partial snapshot, when the
  fetched diff or comments appear to contain a secret value. `repo-pr-status` replaces such a body
  with an explicit omission marker and names the affected pull request in the report.
- The `pr-resolve` Committer no longer refuses a plan with one commit group. When two planned groups
  change the same file, it commits them together and reports the merge instead of attempting
  partial staging and stopping. The Planner now assigns each path to exactly one group.
- The `deliver` and `pr-resolve` Coordinators advance past implementation only when the report
  ends exactly `Status: ready for delivery`. Any other or missing status line stops the run as a
  malformed report instead of starting a Reviewer or Committer that would reject it anyway.
- The `pr-resolve` Committer requires an empty index before staging and returns the posted reply
  IDs even when delivery stops partway; the Coordinator records them, so the Committer never edits
  workflow state and a resumed delivery does not repeat replies.

### Changed

- Each skill assigns its specialists a model tier: `host` for planning, review, and critique;
  `standard` for implementation, evidence gathering, and classification; `light` for mechanical
  delivery. The Coordinator passes a matching smaller model when its delegation tool accepts one,
  never a model more capable than the session's own, and otherwise leaves the client default.
  Agent files still pin no model, so the same files work in every client.
- Added release test rows for local run-artifact creation, secret-bearing snapshots, and
  `pr-resolve` delivery with one group, shared files, a pre-staged index, and partial replies,
  and for model-tier selection.

## 0.6.2 - 2026-11-02

### Fixed

- `pr-resolve` and `pr-review` can start a new run on a pull request that already has a completed
  run. The new run uses the next free numeric suffix, such as `pr-42-resolve-2`, instead of
  stopping because the workflow defined no collision-safe path. `deliver` and `research` now
  follow the same rule when a chosen work ID already exists. No new run reuses or overwrites an
  existing run directory.

### Changed

- Added a release test row for a repeated `pr-review` or `pr-resolve` run on the same pull request.

## 0.6.1 - 2026-10-22

### Fixed

- Skills now resolve specialist agents with one rule in every client: the plugin-scoped
  `startbuilding:<name>` when the delegation tool lists it, otherwise the exact bare name only when
  the tool lists no `startbuilding:`-scoped agent, never a generic or differently named agent. This
  fixes Copilot CLI and VS Code Copilot harness runs that stopped because the specialist was
  reported as unavailable.
- Coordinator `agents:` allowlists now name each own-graph specialist under both its bare and
  scoped names, so a Coordinator reaches only its own specialists whichever form a host matches.

### Changed

- Added agent-name delegation checks for the VS Code Copilot and Local harnesses and for Copilot
  CLI to the release test, plus a Coordinator-entry-point check and Copilot CLI tool-denial checks.
  The repository validator now checks the specialist naming rule's clauses and their order, the
  specialist table rows in every skill, and each Coordinator's `agents:` allowlist.

## 0.6.0 - 2026-10-12

### Added

- Added the `/startbuilding:repo-pr-status` skill graph: takes a read-only snapshot of every open
  pull request in the current repository or a user-named `owner/name` (asking for one when the
  context is not a single GitHub repository), assigns each exactly one status with every matching
  reason tag and a suggested next action, and writes a local Markdown report
  (`intake -> collecting -> classifying -> reported | collection_blocked`, with an explicit
  reclassify loop that reuses the snapshot). It never makes a mutating `gh` call and has no
  approval gate.
- Added the status and tag model: eight statuses in precedence order (`possibly-obsolete`, `stale`,
  `draft`, `blocked`, `waiting-on-author`, `ready-to-merge`, `needs-review`, `unclassified`),
  driving and informational reason tags, and default thresholds of 14 days for `aging`, 30 days
  for `stale`, and 90 days for the time-only `abandoned` rule, overridable per repository in
  `.startbuilding/repo-pr-status.json` when run from the target repository's checkout.
  `blocked` includes approved pull requests waiting on CI
  (`awaiting-ci`) or on branch protection (`blocked-by-protection`), and unanswered reviewer
  comments drive `waiting-on-author`. Base-branch state, linked-issue state, comments, reviews,
  and review threads come from one read-only GraphQL `query` per pull request, which identifies
  bot authors by `__typename` so bot comments never count as reviewer feedback. One more read-only
  GraphQL `query` counts all open pull requests, so the report shows the true total and marks the
  snapshot truncated only when that total exceeds the listed pull requests. Comment, review, and
  thread-reply history beyond the fetched window is noted under Data gaps.
- Added new shared agents: `startbuilding-repo-pr-status-coordinator` and
  `startbuilding-repo-pr-status-analyst`. The Analyst has no shell, edit, or network access.
- Extended `scripts/validate.py` to validate the new skill graph, its agents and configuration
  asset, and the Coordinator's read-only `gh` markers, and to report missing agent files as errors.

### Changed

- Skills no longer tell agents to add `.startbuilding/runs/` to `.gitignore` or suggest it;
  ignoring or committing run artifacts is the user's choice. Delivery still never stages run
  artifacts, and their presence in the working tree no longer blocks delivery.

## 0.5.0 - 2026-10-05

### Changed

- The `deliver` Committer now creates new pull requests as drafts with `gh pr create --draft`
  unless the delivery request explicitly asks for a ready-for-review pull request. It checks for
  an existing pull request with `gh pr view` before committing, only pushes to an existing pull
  request, never edits its title, body, or draft or ready state, and never runs `gh pr ready`. If
  draft creation fails, delivery blocks without retrying and reports the exact `gh pr create`
  command to run. A ready-for-review request against an existing draft delivers and reports the
  `gh pr ready` command to run.

## 0.4.0 - 2026-09-17

### Added

- Added the `/startbuilding:pr-review` skill graph: reviews the diff of the pull request matching
  the current branch like a principal engineer, skips findings that substantively repeat an
  existing PR comment, and posts only human-approved findings as a single `COMMENT`-event pull
  request review with `gh`
  (`intake -> reviewing -> findings_review -> posting -> posted | posting_blocked`).
- Added the `/startbuilding:pr-resolve` skill graph: catalogs and numbers every comment on the
  pull request matching the current branch, assigns each a category and recommendation, plans the
  needed fixes, implements them once approved, commits each planned group separately, pushes, and
  replies to every catalogued comment as appropriate
  (`intake -> cataloging -> plan_review -> implementation -> implementation_blocked | delivery -> delivered | delivery_blocked`).
- Added new shared agents: `startbuilding-pr-review-coordinator`, `startbuilding-pr-reviewer`,
  `startbuilding-pr-commenter`, `startbuilding-pr-resolve-coordinator`,
  `startbuilding-pr-resolve-planner`, `startbuilding-pr-resolve-implementer`, and
  `startbuilding-pr-resolve-committer` (seven agents total across the two new graphs). Every
  mutating agent in both graphs is restricted to plain comments and replies: neither graph can
  submit a review `APPROVE`/`REQUEST_CHANGES` event, merge a pull request, close it, or edit its
  title, description, or labels.
- Extended `scripts/validate.py` to validate the two new skill graphs and their full agent
  inventory alongside `deliver` and `research`.

## 0.3.1 - 2026-09-02

### Changed

- Gave the research Researcher and Skeptic web access (`fetch` for Copilot, `WebSearch` and
  `WebFetch` for Claude), because much of the documentation a research question depends on is
  external. The Researcher now cites each external source with its URL and retrieval date, and the
  Skeptic verifies those citations instead of trusting them. Both remain unable to edit files or run
  commands, and the Merger remains local-only.

## 0.3.0 - 2026-08-26

### Added

- Reframed StartBuilding as a plugin framework for human-in-the-loop agentic graphs, with
  `deliver` and `research` as its two current skill graphs.
- Added the `/startbuilding:research` skill graph: a read-only investigation and recommendation
  workflow with its own coordinator, artifact contract, and workflow stages
  (`intake -> researching -> critiquing -> synthesizing -> recommendation_review -> researching | completed`).
- Added four new shared agents: `startbuilding-research-coordinator`, `startbuilding-researcher`,
  `startbuilding-skeptic`, and `startbuilding-merger`. The three specialists are strictly read-only
  in both Copilot and Claude vocabularies.
- Generalized `scripts/validate.py` to validate every skill graph and its full agent inventory
  instead of a single hardcoded graph.

## 0.2.0 - 2026-07-26

### Changed

- Replaced Git-hash-bound plan approval with a lightweight current-plan artifact pointer.
- Replaced formal review approval records with a simple delivery confirmation after independent
  review.
- Limited default implementation validation to focused checks plus explicitly configured or
  repository-required commands, and directed reviewers to reuse existing results.
- Consolidated branch, secret, reviewed-path, staging, and GitHub checks at the Committer boundary.

## 0.1.2 - 2026-07-26

### Fixed

- Unified Copilot, VS Code, and Claude Code on one shared `agents/*.agent.md` inventory.
- Added dual-vocabulary tool allowlists so each host preserves native role boundaries while ignoring
  unsupported tool names.
- Made Copilot CLI installation the tested path for VS Code Agent Host discovery, eliminating the
  duplicate Claude-format agent set.

## 0.1.1 - 2026-07-26

### Fixed

- Added a higher-precedence VS Code manifest so direct source installations use the Copilot-native
  agents instead of treating the colocated Claude marketplace as the plugin format.
- Added delegated Planner and Implementer tool-availability checks to VS Code acceptance testing.

## 0.1.0 - 2026-07-26

### Added

- Shared `/startbuilding:deliver` workflow for planning, implementation, independent review, and
  pull-request delivery.
- Explicit plan and review approval gates bound to artifact content hashes.
- Durable, resumable local run artifacts under `.startbuilding/runs/`.
- Native least-privilege agent sets for VS Code, GitHub Copilot CLI, and Claude Code.
- Direct Git installation metadata and a self-hosted Claude plugin catalog.
- Static repository validation and cross-client acceptance guidance.
