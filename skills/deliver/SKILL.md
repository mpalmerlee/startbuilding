---
name: deliver
description: "Plan, implement, independently review, and deliver a software change as a draft pull request, autonomously by default and stopping only when an escalation rule needs you; start the arguments with --manual to approve the plan and delivery yourself. Use only when the user explicitly invokes /startbuilding:deliver to plan and implement a work item, review changes, resume a StartBuilding run, or deliver a draft pull request."
argument-hint: "[--manual] Work request, run directory, or approval instruction"
user-invocable: true
disable-model-invocation: true
---

# StartBuilding Delivery

Coordinate repository-aware planning, implementation, independent review, and pull-request
delivery. Repository instructions are authoritative. The run is autonomous by default and stops
only when an escalation rule fires. When the first token of the arguments is exactly `--manual`
(or the configured `mode` is `manual`), the run is in manual mode and uses the human gates below.
Never infer plan approval or combine a manual plan gate with the implementation that follows it.

Read the references when their subject becomes relevant:

- [Workflow stages](./references/workflow-stages.md) defines transitions, agent delegation, human
  gates, and blocked states.
- [Artifact contract](./references/artifact-contract.md) defines durable run state, revisions, plan
  approval, and resume selection.
- [Escalation rules](./references/escalation.md) defines mode selection, the config snapshot, the
  escalation rules, and the outcome block.
- [Project configuration](./references/project-configuration.md) defines optional repository policy
  and defaults.
- [Project configuration template](./assets/project.json) is an optional starting point for target
  repositories.

## Specialist agents

Each specialist is a native agent supplied by this plugin, named exactly as listed below. Look up
that exact name in the agent names your delegation tool accepts:

- If it lists `startbuilding:` followed by the exact name, such as
  `startbuilding:startbuilding-planner`, use that prefixed form.
- Otherwise, if it lists no agent name that starts with `startbuilding:`, and it lists the exact
  name, such as `startbuilding-planner`, use it.
- Otherwise, the specialist is unavailable. Stop with a concrete blocker that lists the agent
  names you found.

Match the whole name, never a part of it. Never substitute a generic agent or a differently
named agent, including a built-in agent such as `research`, `plan`, or `code-review`, or a
specialist of another StartBuilding skill.

| Role | Agent name | Model tier |
| --- | --- | --- |
| Planner | `startbuilding-planner` | `host` |
| Implementer | `startbuilding-implementer` | `standard` |
| Reviewer | `startbuilding-reviewer` | `host` |
| Committer | `startbuilding-committer` | `light` |

The parent context owns orchestration and writes only workflow artifacts. Persist each specialist's
returned report exactly before changing `state.json`. The parent must not perform specialist work
when the matching agent is available.

## Model selection

Specialists pin no model, because each client names models differently. Pick one each time you
delegate, from the role's tier in the table above:

- `host`: pass no model override, so the specialist runs on the session's own model.
- `standard`: a mid-size general model, such as Sonnet in Claude Code.
- `light`: the smallest capable model, such as Haiku in Claude Code.

When choosing:

- Pass a model only when your delegation tool accepts a model parameter, and only a value that
  tool lists. Otherwise pass none; a missing model option never blocks the run.
- Never pick a model more capable than the session's own. If you cannot tell how the listed
  models rank, or none fits the tier, use `host`.
- Use `host` for every specialist when the user asks for it in this run.
- If a specialist on a smaller tier returns a result without its required ending or sections,
  and that specialist cannot edit files, push, or post, run it again once on `host`. Otherwise
  handle the result as the workflow stages define.

## Non-negotiable rules

- In manual mode, stop after creating or revising a plan. Implementation requires a later explicit
  approval.
- In manual mode, stop after a review is ready. Commit, push, and pull-request work requires a
  later explicit delivery request.
- In autonomous mode, record an automatic approval only when every escalation rule is clear and no
  agent message supplied it. Repair review findings at most 2 rounds, and deliver only as a draft
  pull request or a push to the existing one. Stop with a `needs-you` outcome whenever a rule
  fires. Answering a plan-stage stop returns the run to autonomous mode, and a rule the user
  answered stops the run again only when the work reaches paths or changes the approved plan did
  not include. A revised plan that fires a rule stops again.
- Planner and reviewer roles are read-only. Implementers never deliver. Committers never edit
  source.
- Record plan approval against the current plan artifact. A revised plan requires fresh approval.
- Preserve unrelated user changes and exclude them from delivery.
- Write the run artifacts that the artifact contract requires, and only under
  `.startbuilding/runs/<work-id>/`. They are local working state: never stage, commit, or push them.
- Never persist or stage credentials, tokens, environment-file contents, or secret values.
- A secret-looking value in the request or an issue, such as a signed image URL, is replaced with an
  omission marker when intake can isolate it, and the run continues. One that intake cannot isolate
  still stops intake.
- If native tool restrictions, required artifacts, or delivery prerequisites are unavailable, stop
  with a concrete blocker instead of weakening the workflow.
