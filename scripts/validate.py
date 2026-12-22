#!/usr/bin/env python3

import json
import os
import re
import sys
from pathlib import Path

SKILLS = {
    "deliver": {
        "markers": (
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/project-configuration.md",
            "./references/escalation.md",
            "`--manual`",
            "./assets/project.json",
            "startbuilding-planner",
            "startbuilding:startbuilding-planner",
        ),
    },
    "research": {
        "markers": (
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./assets/research-project.json",
            "startbuilding-researcher",
            "startbuilding:startbuilding-researcher",
        ),
    },
    "pr-review": {
        "markers": (
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/escalation.md",
            "`--manual`",
            "startbuilding-pr-reviewer",
            "startbuilding:startbuilding-pr-reviewer",
        ),
    },
    "pr-resolve": {
        "markers": (
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/escalation.md",
            "`--manual`",
            "startbuilding-pr-resolve-planner",
            "startbuilding:startbuilding-pr-resolve-planner",
        ),
    },
    "repo-pr-status": {
        "markers": (
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/status-rules.md",
            "./assets/repo-pr-status-config.json",
            "startbuilding-repo-pr-status-analyst",
            "startbuilding:startbuilding-repo-pr-status-analyst",
        ),
    },
}

# Specialist naming rule clauses, in the order they must appear (whitespace-normalized).
NAMING_RULE_MARKERS = (
    "use that prefixed form.",
    "lists no agent name that starts with `startbuilding:`, and it lists the exact name",
    "Stop with a concrete blocker that lists the agent names you found.",
    "Never substitute a generic agent or a differently named agent",
)
INVOCATION_PHRASE = "Use only when the user explicitly invokes /startbuilding:{skill}"
STALE_NAMING_TABLE = "| VS Code and Copilot | Claude Code |"

DELIVER_IMPLEMENTATION_STATUS = "Status: ready for review"
PR_RESOLVE_IMPLEMENTATION_STATUS = "Status: ready for delivery"
# (workflow, stage the Coordinator advances to, gating Implementer status, Implementer agent)
IMPLEMENTATION_GATES = (
    (
        "deliver",
        "automated_review",
        DELIVER_IMPLEMENTATION_STATUS,
        "agents/startbuilding-implementer.agent.md",
    ),
    (
        "pr-resolve",
        "delivery",
        PR_RESOLVE_IMPLEMENTATION_STATUS,
        "agents/startbuilding-pr-resolve-implementer.agent.md",
    ),
)
GATE_PHRASE = "only when the report's last line is exactly"
ENDING_PHRASE = "End with exactly one of:"
BLOCKED_STATUS = "Status: blocked"

# Writers must omit AI attribution; Coordinators must not redo their own run's output over it.
ATTRIBUTION_SHARED_RULE = " ".join(
    (
        'Include no `Co-Authored-By` or other trailer naming an AI model, assistant, or tool, and no',
        '"Generated with" footer. This rule overrides any attribution instruction from the host',
        "client. If a Git hook or client setting still adds such a line, report it under skipped",
        "actions and never amend, rewrite, or re-post to remove it.",
    )
)
ATTRIBUTION_COORDINATOR_RULE = " ".join(
    (
        "StartBuilding output carries no AI attribution. Never flag, correct, amend, or redo a",
        "commit, pull request, review, or comment that your own delivery or posting stage produced",
        "in this run because of its attribution lines or the model they name. This rule never",
        "overrides an explicit user request, an approved plan item, or a review finding about",
        "attribution.",
    )
)
# Writer role: (role-specific opening, success status, its Coordinator).
ATTRIBUTION_ROLES = {
    "committer": (
        "Write every commit message and the pull-request title and body with no AI attribution.",
        "delivered",
        "coordinator",
    ),
    "pr-resolve-committer": (
        "Write every commit message and reply with no AI attribution.",
        "delivered",
        "pr-resolve-coordinator",
    ),
    "pr-commenter": (
        "Write the review and every comment with no AI attribution.",
        "posted",
        "pr-review-coordinator",
    ),
}


def gate_errors(text: str, stage: str, status: str) -> list[str]:
    """Check the single status gate sentence and its blocked branch."""
    flat = " ".join(text.split())
    errors = []
    if flat.count(GATE_PHRASE) != 1:
        errors.append(f"must contain exactly one `{GATE_PHRASE}` gate")
    if f"Set stage `{stage}` {GATE_PHRASE} `{status}`" not in flat:
        errors.append(f"must advance to {stage} on `{status}`")
    if f"ends `{BLOCKED_STATUS}`, set stage `implementation_blocked`" not in flat:
        errors.append(f"must set implementation_blocked when the report ends `{BLOCKED_STATUS}`")
    return errors


def ending_errors(text: str, status: str) -> list[str]:
    """Check the Implementer's `End with exactly one of:` bullets."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == ENDING_PHRASE]
    if len(starts) != 1:
        return [f"must contain exactly one `{ENDING_PHRASE}` line"]
    found = []
    for line in lines[starts[0] + 1 :]:
        if not line.strip():
            continue
        match = re.fullmatch(r"- `([^`]*)`", line.strip())
        if not match:
            break
        found.append(match.group(1))
    if found != [status, BLOCKED_STATUS]:
        return [f"ending list must be `{status}` and `{BLOCKED_STATUS}`, found {found}"]
    return []


def self_check_gates() -> list[str]:
    """Run the gate helpers on synthetic text so a weakened helper fails validation."""
    stage, status, other = "automated_review", "Status: ready for review", "Status: ready for delivery"

    def gate(st: str) -> str:
        return (
            f"Set stage `{stage}` {GATE_PHRASE} `{st}`. If it\n"
            f"ends `{BLOCKED_STATUS}`, set stage `implementation_blocked` and stop.\n"
        )

    def ending(*items: str) -> str:
        return ENDING_PHRASE + "\n\n" + "".join(f"- `{item}`\n" for item in items)

    cases = (
        ("correct gate and ending", not gate_errors(gate(status), stage, status)
         and not ending_errors(ending(status, BLOCKED_STATUS), status)),
        ("old status in gate", bool(gate_errors(gate(other), stage, status))),
        ("conflicting second gate",
         bool(gate_errors(gate(status) + gate(other), stage, status))),
        ("missing blocked branch",
         bool(gate_errors(gate(status).replace(BLOCKED_STATUS, "x"), stage, status))),
        ("third ending status",
         bool(ending_errors(ending(status, BLOCKED_STATUS, other), status))),
        ("ending names a different status",
         bool(ending_errors(ending(other, BLOCKED_STATUS), status))),
    )
    return [f"Validator self-check failed: {name}" for name, ok in cases if not ok]

# Every autonomous-capable Coordinator names the flag, both modes, and the config snapshot.
MODE_MARKERS = ("`--manual`", "autonomous mode", "manual mode", "config.json")

ESCALATION_START = "<!-- shared-escalation-core:start -->"
ESCALATION_END = "<!-- shared-escalation-core:end -->"
ESCALATION_FILES = (
    "skills/deliver/references/escalation.md",
    "skills/pr-review/references/escalation.md",
    "skills/pr-resolve/references/escalation.md",
)
ESCALATION_CORE_MARKERS = (
    *(f"{n}. **" for n in range(1, 10)),
    "`--manual`",
    "criticalPaths",
    "resumed",
    "config.json",
    "Config:",
)
# Markers each artifact contract must carry for the approval record and config snapshot.
ARTIFACT_CONTRACT_MARKERS = {
    "deliver": ('"approvedBy"', '"basis"', "config.json", '"resumed"'),
    "pr-resolve": ('"approvedBy"', '"basis"', "config.json", '"resumed"'),
    "pr-review": (
        '"approvedBy"',
        "config.json",
        '"verdict"',
        '"stillOpenBlocking"',
        '"currentDiff"',
        '"currentComments"',
    ),
}
# Markers each skill's own rules (after the shared core) must carry.
ESCALATION_SKILL_MARKERS = {
    "skills/pr-review/references/escalation.md": (
        "Verdict: ready to merge | changes needed | none",
        "Findings: <n> high, <n> medium, <n> low, <n> nit; <n> still-open blocking | none",
        "`Findings: none`",
        "`high` and `medium` block merging",
    ),
}
# Markers each workflow-stages file must carry, checked with whitespace normalized.
WORKFLOW_STAGE_MARKERS = {
    "skills/pr-review/references/workflow-stages.md": (
        "## Verdict check",
        "Record it in `state.json` `verdict`",
        "without writing `outcome.md`",
        "`pageInfo.endCursor`",
        "top-level review bodies",
        "The counts cover the whole findings artifact",
        "set the stage to `reviewing`",
        "A resumed run starts the check over",
        "update `pullRequest.headSha`, `currentDiff`, and `currentComments`",
        "the snapshot at `currentComments`",
    ),
}


def escalation_core_errors(texts: dict[str, str]) -> list[str]:
    """Check each escalation file's shared core block, and that all blocks are identical."""
    errors = []
    blocks = {}
    for name, text in texts.items():
        if text.count(ESCALATION_START) != 1 or text.count(ESCALATION_END) != 1:
            errors.append(f"{name} must contain exactly one start and one end core marker")
            continue
        start = text.index(ESCALATION_START) + len(ESCALATION_START)
        end = text.index(ESCALATION_END)
        if end < start:
            errors.append(f"{name} core end marker comes before the start marker")
            continue
        block = text[start:end]
        if not block.strip():
            errors.append(f"{name} core block is empty")
            continue
        for marker in ESCALATION_CORE_MARKERS:
            if marker not in block:
                errors.append(f"{name} core block is missing: {marker}")
        blocks[name] = block
    if len(set(blocks.values())) > 1:
        reference = next(iter(blocks.values()))
        for name, block in blocks.items():
            if block != reference:
                errors.append(f"{name} core block differs from the other escalation files")
    return errors


def self_check_escalation() -> list[str]:
    """Run the escalation helper on synthetic text so a weakened helper fails validation."""
    body = "\n".join(ESCALATION_CORE_MARKERS) + "\n"

    def doc(block: str, tail: str = "") -> str:
        return f"head\n{ESCALATION_START}\n{block}{ESCALATION_END}\n{tail}"

    def check(texts: dict[str, str]) -> bool:
        return bool(escalation_core_errors(texts))

    good = {"a": doc(body, "x"), "b": doc(body, "y"), "c": doc(body)}
    cases = (
        ("identical core blocks", not escalation_core_errors(good)),
        ("one differing character", check({**good, "b": doc(body + "z\n")})),
        ("missing end marker", check({**good, "b": good["b"].replace(ESCALATION_END, "")})),
        ("duplicate start marker", check({**good, "b": ESCALATION_START + good["b"]})),
        (
            "end marker before start",
            check({**good, "b": f"{ESCALATION_END}\n{body}{ESCALATION_START}\n"}),
        ),
        ("empty block", check({**good, "b": doc("")})),
        (
            "block missing rule 9",
            check({k: doc(body.replace("9. **", "9 ")) for k in good}),
        ),
        (
            "block missing Config:",
            check({k: doc(body.replace("Config:", "Cfg")) for k in good}),
        ),
    )
    return [f"Validator self-check failed: {name}" for name, ok in cases if not ok]


GRAPHS = {
    "deliver": {
        "roles": ("coordinator", "planner", "implementer", "reviewer", "committer"),
        "tools": {
            "coordinator": '[read, search, edit, execute, agent, Read, ToolSearch, Glob, Grep, Write, Edit, Bash, "Agent(startbuilding:startbuilding-planner, startbuilding:startbuilding-implementer, startbuilding:startbuilding-reviewer, startbuilding:startbuilding-committer)"]',
            "planner": "[read, search, Read, ToolSearch, Glob, Grep]",
            "implementer": "[read, search, edit, execute, Read, ToolSearch, Glob, Grep, Edit, Write, Bash]",
            "reviewer": "[read, search, execute, Read, ToolSearch, Glob, Grep, Bash]",
            "committer": "[read, execute, Read, ToolSearch, Glob, Grep, Bash]",
        },
        "contract_markers": {
            "coordinator": MODE_MARKERS,
            "planner": ("Status: awaiting approval", "## Acceptance criteria", "## Escalation"),
            "implementer": ("planApproval.artifact", DELIVER_IMPLEMENTATION_STATUS),
            "reviewer": ("Verdict: changes requested", "Verdict: ready for delivery", "## Escalation"),
            "committer": (
                "## Decisions",
                "## Check visually",
                "gh auth status",
                "git add -A",
                "Status: delivered",
                "create it as a draft with `gh pr create --draft`",
                "Never run `gh pr ready`",
            ),
        },
    },
    "research": {
        "roles": ("research-coordinator", "researcher", "skeptic", "merger"),
        "tools": {
            "research-coordinator": '[read, search, edit, execute, agent, Read, ToolSearch, Glob, Grep, Write, Edit, Bash, "Agent(startbuilding:startbuilding-researcher, startbuilding:startbuilding-skeptic, startbuilding:startbuilding-merger)"]',
            "researcher": "[read, search, fetch, Read, ToolSearch, Glob, Grep, WebSearch, WebFetch]",
            "skeptic": "[read, search, fetch, Read, ToolSearch, Glob, Grep, WebSearch, WebFetch]",
            "merger": "[read, search, Read, ToolSearch, Glob, Grep]",
        },
        "contract_markers": {
            "researcher": ("Status: findings ready",),
            "skeptic": ("Status: critique ready",),
            "merger": ("Status: recommendation ready",),
        },
    },
    "pr-review": {
        "roles": ("pr-review-coordinator", "pr-reviewer", "pr-commenter"),
        "tools": {
            "pr-review-coordinator": '[read, search, edit, execute, agent, Read, ToolSearch, Glob, Grep, Write, Edit, Bash, "Agent(startbuilding:startbuilding-pr-reviewer, startbuilding:startbuilding-pr-commenter)"]',
            "pr-reviewer": "[read, search, Read, ToolSearch, Glob, Grep]",
            "pr-commenter": "[read, execute, Read, ToolSearch, Glob, Grep, Bash]",
        },
        "contract_markers": {
            "pr-review-coordinator": MODE_MARKERS,
            "pr-reviewer": (
                "Status: findings ready",
                "## Escalation",
                "`high`, blocking",
                "`medium`, blocking",
                "`low`, not blocking",
                "`nit`, not blocking",
                "## Still-open existing comments",
                "each finding in a top-level review body",
                "## Verdict",
                "Verdict: ready to merge | changes needed",
                "Findings: <n> high, <n> medium, <n> low, <n> nit; <n> still-open blocking",
            ),
            "pr-commenter": (
                "including its severity label",
                "lines built from `state.json`",
                "gh auth status",
                "REQUEST_CHANGES",
                "Status: posted",
                "(`approvedBy` `user` or `auto`)",
            ),
        },
    },
    "pr-resolve": {
        "roles": (
            "pr-resolve-coordinator",
            "pr-resolve-planner",
            "pr-resolve-implementer",
            "pr-resolve-committer",
        ),
        "tools": {
            "pr-resolve-coordinator": '[read, search, edit, execute, agent, Read, ToolSearch, Glob, Grep, Write, Edit, Bash, "Agent(startbuilding:startbuilding-pr-resolve-planner, startbuilding:startbuilding-pr-resolve-implementer, startbuilding:startbuilding-pr-resolve-committer)"]',
            "pr-resolve-planner": "[read, search, Read, ToolSearch, Glob, Grep]",
            "pr-resolve-implementer": "[read, search, edit, execute, Read, ToolSearch, Glob, Grep, Edit, Write, Bash]",
            "pr-resolve-committer": "[read, execute, Read, ToolSearch, Glob, Grep, Bash]",
        },
        "contract_markers": {
            "pr-resolve-coordinator": MODE_MARKERS,
            "pr-resolve-planner": ("Status: awaiting approval", "## Escalation"),
            "pr-resolve-implementer": (
                "planApproval.artifact",
                "## Escalation",
                PR_RESOLVE_IMPLEMENTATION_STATUS,
            ),
            "pr-resolve-committer": (
                "gh auth status",
                "git add -A",
                "Status: delivered",
                f"Require the current implementation report to end `{PR_RESOLVE_IMPLEMENTATION_STATUS}`",
            ),
        },
    },
    "repo-pr-status": {
        "roles": ("repo-pr-status-coordinator", "repo-pr-status-analyst"),
        "tools": {
            "repo-pr-status-coordinator": '[read, search, edit, execute, agent, Read, ToolSearch, Glob, Grep, Write, Edit, Bash, "Agent(startbuilding:startbuilding-repo-pr-status-analyst)"]',
            "repo-pr-status-analyst": "[read, search, Read, ToolSearch, Glob, Grep]",
        },
        "contract_markers": {
            "repo-pr-status-analyst": ("Status: report ready",),
            "repo-pr-status-coordinator": ("gh auth status", "-X GET", "mutation", "untrusted data"),
        },
    },
}


class Validation:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.errors: list[str] = []

    def fail(self, message: str) -> None:
        self.errors.append(message)

    def is_transient_run_artifact(self, path: Path) -> bool:
        parts = path.relative_to(self.root).parts
        return parts[:2] == (".startbuilding", "runs")

    def require_file(self, relative_path: str) -> Path:
        path = self.root / relative_path
        if not path.is_file():
            self.fail(f"Missing required file: {relative_path}")
        return path

    def read_json(self, relative_path: str) -> dict:
        path = self.require_file(relative_path)
        if not path.is_file():
            return {}
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            self.fail(f"Invalid JSON in {relative_path}: {error}")
            return {}
        if not isinstance(value, dict):
            self.fail(f"Expected a JSON object in {relative_path}")
            return {}
        return value

    def read_frontmatter(self, relative_path: str) -> tuple[dict[str, str], str]:
        path = self.require_file(relative_path)
        if not path.is_file():
            return {}, ""
        text = path.read_text(encoding="utf-8")
        match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.DOTALL)
        if not match:
            self.fail(f"Missing or malformed frontmatter: {relative_path}")
            return {}, text

        fields: dict[str, str] = {}
        for line in match.group(1).splitlines():
            if line.startswith((" ", "-")) or ":" not in line:
                continue
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip('"')
        return fields, match.group(2)

    def validate_manifests(self) -> None:
        copilot = self.read_json("plugin.json")
        vscode = self.read_json(".plugin/plugin.json")
        claude = self.read_json(".claude-plugin/plugin.json")
        marketplace = self.read_json(".claude-plugin/marketplace.json")

        for key in ("name", "description", "version", "repository", "license"):
            if copilot.get(key) != vscode.get(key):
                self.fail(f"Manifest field differs between Copilot and VS Code: {key}")
            if copilot.get(key) != claude.get(key):
                self.fail(f"Manifest field differs between clients: {key}")

        name = copilot.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            self.fail("Plugin name must be lowercase kebab-case")
        if not isinstance(copilot.get("version"), str) or not re.fullmatch(
            r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)",
            copilot.get("version", ""),
        ):
            self.fail("Plugin version must be semantic MAJOR.MINOR.PATCH")

        if copilot.get("agents") != "agents/":
            self.fail("Copilot manifest must use shared agents/")
        if copilot.get("skills") != "skills/":
            self.fail("Copilot manifest must use skills/")
        if vscode.get("agents") != "agents/":
            self.fail("VS Code precedence manifest must use shared agents/")
        if vscode.get("skills") != "skills/":
            self.fail("VS Code precedence manifest must use skills/")

        if "agents" in claude:
            self.fail("Claude manifest must use default agents/ discovery")
        if not (self.root / "agents").is_dir():
            self.fail("Missing Claude default agent directory")

        plugins = marketplace.get("plugins")
        if marketplace.get("name") != name or not isinstance(plugins, list) or len(plugins) != 1:
            self.fail("Marketplace must contain the single StartBuilding plugin")
        elif plugins[0].get("name") != name or plugins[0].get("source") != "./":
            self.fail("Marketplace plugin identity or source is invalid")
        if marketplace.get("metadata", {}).get("version") != copilot.get("version"):
            self.fail("Marketplace and plugin versions differ")

    def validate_skill(self) -> None:
        skill_dir = self.root / "skills"
        found_skills = sorted(p.name for p in skill_dir.iterdir() if p.is_dir()) if skill_dir.is_dir() else []
        if found_skills != sorted(SKILLS):
            self.fail(f"Expected skill directories {sorted(SKILLS)}, found {found_skills}")

        for skill_name, spec in SKILLS.items():
            fields, body = self.read_frontmatter(f"skills/{skill_name}/SKILL.md")
            if fields.get("name") != skill_name:
                self.fail(f"Skill name must be {skill_name}")
            if not fields.get("description"):
                self.fail(f"Skill description is required for {skill_name}")
            # Heavy workflows run only from an explicit slash command.
            if fields.get("user-invocable") != "true":
                self.fail(f"Skill {skill_name} must be user-invocable")
            if fields.get("disable-model-invocation") != "true":
                self.fail(f"Skill {skill_name} must disable model invocation")
            phrase = INVOCATION_PHRASE.format(skill=skill_name)
            if phrase not in fields.get("description", ""):
                self.fail(f"Skill {skill_name} description must say: {phrase}")
            for marker in spec["markers"]:
                if marker not in body:
                    self.fail(f"Skill {skill_name} is missing contract marker: {marker}")
            # Specialist naming rule: every specialist in the table, one ordered rule, no
            # per-client table.
            for role in GRAPHS[skill_name]["roles"][1:]:
                if f"| `startbuilding-{role}` |" not in body:
                    self.fail(f"Skill {skill_name} is missing table row for startbuilding-{role}")
            flat = " ".join(body.split())
            positions = []
            for marker in NAMING_RULE_MARKERS:
                position = flat.find(marker)
                if position < 0:
                    self.fail(f"Skill {skill_name} is missing naming rule clause: {marker}")
                positions.append(position)
            if all(p >= 0 for p in positions) and positions != sorted(set(positions)):
                self.fail(f"Skill {skill_name} has naming rule clauses out of order")
            if STALE_NAMING_TABLE in body:
                self.fail(f"Skill {skill_name} still uses the per-client specialist table")

        for relative_path, markers in WORKFLOW_STAGE_MARKERS.items():
            path = self.require_file(relative_path)
            flat = " ".join(path.read_text(encoding="utf-8").split()) if path.is_file() else ""
            for marker in markers:
                if marker not in flat:
                    self.fail(f"{relative_path} is missing marker: {marker}")

        for workflow, stage, status, agent in IMPLEMENTATION_GATES:
            stages = self.require_file(f"skills/{workflow}/references/workflow-stages.md")
            if stages.is_file():
                for error in gate_errors(stages.read_text(encoding="utf-8"), stage, status):
                    self.fail(f"{workflow} stage gate {error}")
            implementer = self.require_file(agent)
            if implementer.is_file():
                for error in ending_errors(implementer.read_text(encoding="utf-8"), status):
                    self.fail(f"{workflow} Implementer {error}")

        config = self.read_json("skills/deliver/assets/project.json")
        if config.get("version") != 1:
            self.fail("Project configuration version must be 1")
        if config.get("branchPrefix") != "startbuilding/":
            self.fail("Default branch prefix must be startbuilding/")
        protected = config.get("protectedPaths")
        if not isinstance(protected, list) or ".startbuilding/runs/" not in protected:
            self.fail("Run artifacts must be protected")

        if "mode" in config and config["mode"] not in ("autonomous", "manual"):
            self.fail("Project configuration mode must be autonomous or manual")
        if "criticalPaths" in config and config["criticalPaths"] != []:
            self.fail("Project configuration template must not pre-fill criticalPaths")
        if "sources" in config:
            self.fail("Project configuration template must not contain sources")

        research_config = self.read_json("skills/research/assets/research-project.json")
        if research_config.get("version") != 1:
            self.fail("Research project configuration version must be 1")

        status_config = self.read_json("skills/repo-pr-status/assets/repo-pr-status-config.json")
        if status_config.get("version") != 1:
            self.fail("Repo PR status configuration version must be 1")

    def validate_escalation(self) -> None:
        texts = {}
        for relative_path in ESCALATION_FILES:
            path = self.require_file(relative_path)
            if path.is_file():
                texts[relative_path] = path.read_text(encoding="utf-8")
        for error in escalation_core_errors(texts):
            self.fail(f"Escalation rules: {error}")
        for relative_path, markers in ESCALATION_SKILL_MARKERS.items():
            text = texts.get(relative_path, "")
            tail = text.split(ESCALATION_END, 1)[1] if ESCALATION_END in text else ""
            tail = " ".join(tail.split())
            for marker in markers:
                if marker not in tail:
                    self.fail(f"{relative_path} skill rules are missing marker: {marker}")
        for skill_name, markers in ARTIFACT_CONTRACT_MARKERS.items():
            path = self.require_file(f"skills/{skill_name}/references/artifact-contract.md")
            text = path.read_text(encoding="utf-8") if path.is_file() else ""
            for marker in markers:
                if marker not in text:
                    self.fail(f"{skill_name} artifact contract is missing marker: {marker}")

    def validate_agents(self) -> None:
        agent_dir = self.root / "agents"
        agent_files = sorted(agent_dir.glob("*.agent.md")) if agent_dir.is_dir() else []
        expected_total = sum(len(graph["roles"]) for graph in GRAPHS.values())
        if len(agent_files) != expected_total:
            self.fail(f"Expected exactly {expected_total} shared agents, matching the known graphs")

        for skill_name, graph in GRAPHS.items():
            roles = graph["roles"]
            coordinator_role = roles[0]
            agent_names = {role: f"startbuilding-{role}" for role in roles}

            for role in roles:
                agent_path = f"agents/startbuilding-{role}.agent.md"
                agent_fields, _ = self.read_frontmatter(agent_path)

                if agent_fields.get("name") != agent_names[role]:
                    self.fail(f"Invalid shared agent name for {role}")
                if agent_fields.get("tools") != graph["tools"][role]:
                    self.fail(f"Invalid shared tools for {role}")

                if role == coordinator_role:
                    # Coordinators have no frontmatter flag, so the description is the only guard.
                    phrase = INVOCATION_PHRASE.format(skill=skill_name)
                    if phrase not in agent_fields.get("description", ""):
                        self.fail(f"Shared {coordinator_role} description must say: {phrase}")
                else:
                    if agent_fields.get("agents") != "[]":
                        self.fail(f"Shared {role} must prevent subagent use")
                    if agent_fields.get("user-invocable") != "false":
                        self.fail(f"Shared {role} must be hidden from the normal picker")

            coordinator_path = self.require_file(
                f"agents/startbuilding-{coordinator_role}.agent.md"
            )
            coordinator_text = (
                coordinator_path.read_text(encoding="utf-8") if coordinator_path.is_file() else ""
            )
            for role in roles[1:]:
                if agent_names[role] not in coordinator_text:
                    self.fail(f"Shared {coordinator_role} is missing {agent_names[role]}")

            # Coordinator agents: list names both forms of only its own specialists.
            expected_agents = set()
            for role in roles[1:]:
                expected_agents.update({agent_names[role], f"startbuilding:{agent_names[role]}"})
            frontmatter = re.match(r"\A---\n(.*?\n)---\n", coordinator_text, re.DOTALL)
            agents_block = re.search(
                r"^agents:\n((?:  - .*\n)+)", frontmatter.group(1) if frontmatter else "", re.M
            )
            listed_agents = set()
            if agents_block:
                for line in agents_block.group(1).splitlines():
                    listed_agents.add(line.strip()[2:].strip().strip('"').strip("'"))
            for name in sorted(expected_agents - listed_agents):
                self.fail(f"Shared {coordinator_role} agents: list is missing {name}")
            for name in sorted(listed_agents - expected_agents):
                self.fail(f"Shared {coordinator_role} agents: list has unexpected {name}")

            for role, markers in graph["contract_markers"].items():
                role_path = self.require_file(f"agents/startbuilding-{role}.agent.md")
                text = role_path.read_text(encoding="utf-8") if role_path.is_file() else ""
                for marker in markers:
                    if marker not in text:
                        self.fail(f"{role} is missing contract marker: {marker}")

    def validate_attribution(self) -> None:
        for writer, (opening, status, coordinator) in ATTRIBUTION_ROLES.items():
            closing = f"That line alone is not a failure; still end `Status: {status}`."
            for role, rules in (
                (writer, (opening, ATTRIBUTION_SHARED_RULE, closing)),
                (coordinator, (ATTRIBUTION_COORDINATOR_RULE,)),
            ):
                path = self.root / f"agents/startbuilding-{role}.agent.md"
                flat = " ".join(path.read_text(encoding="utf-8").split()) if path.is_file() else ""
                for rule in rules:
                    if rule not in flat:
                        self.fail(f"{role} is missing attribution rule: {rule}")

    def validate_markdown_links(self) -> None:
        pattern = re.compile(r"\[[^]]+\]\(([^)]+)\)")
        for path in self.root.rglob("*.md"):
            if ".git" in path.parts or self.is_transient_run_artifact(path):
                continue
            for target in pattern.findall(path.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                relative_target = target.split("#", 1)[0]
                if relative_target and not (path.parent / relative_target).resolve().exists():
                    self.fail(f"Broken Markdown link in {path.relative_to(self.root)}: {target}")

    def validate_repository_files(self) -> None:
        required_files = (
            "README.md",
            "LICENSE",
            "CHANGELOG.md",
            "AGENTS.md",
            "docs/architecture.md",
            "docs/contributing.md",
            "docs/testing.md",
            ".github/workflows/validate.yml",
        )
        for relative_path in required_files:
            self.require_file(relative_path)

        readme = self.require_file("README.md")
        if readme.is_file():
            readme_text = readme.read_text(encoding="utf-8")
            for marker in (
                "/startbuilding:deliver",
                "/startbuilding:research",
                "/startbuilding:repo-pr-status",
                "copilot plugin install mpalmerlee/startbuilding",
                "claude plugin marketplace add mpalmerlee/startbuilding",
                "VS Code also discovers plugins installed by Copilot CLI",
            ):
                if marker not in readme_text:
                    self.fail(f"README is missing release marker: {marker}")

        license_path = self.require_file("LICENSE")
        if license_path.is_file() and not license_path.read_text(encoding="utf-8").startswith(
            "MIT License"
        ):
            self.fail("LICENSE must contain the MIT license")

        gitignore = self.require_file(".gitignore")
        if gitignore.is_file() and ".startbuilding/runs/" not in gitignore.read_text(
            encoding="utf-8"
        ).splitlines():
            self.fail(".gitignore must exclude .startbuilding/runs/")

        workflow = self.require_file(".github/workflows/validate.yml")
        if workflow.is_file():
            workflow_text = workflow.read_text(encoding="utf-8")
            for marker in ("./scripts/validate.sh", "claude plugin validate . --strict"):
                if marker not in workflow_text:
                    self.fail(f"CI workflow is missing validation marker: {marker}")

    def validate_text_files(self) -> None:
        stale_exclusions = {"plan.md", "scripts/validate.py"}
        stale_patterns = (".relay" + "step", ".start" + "dev", "software-" + "delivery")
        text_suffixes = {".md", ".json", ".py", ".sh", ".yml", ".yaml"}
        for path in self.root.rglob("*"):
            is_extensionless_text = path.name in {"LICENSE", ".gitignore"}
            if (
                not path.is_file()
                or ".git" in path.parts
                or self.is_transient_run_artifact(path)
                or (path.suffix not in text_suffixes and not is_extensionless_text)
            ):
                continue
            relative = path.relative_to(self.root).as_posix()
            data = path.read_bytes()
            if any(byte > 127 for byte in data):
                self.fail(f"Non-ASCII content: {relative}")
            if data and not data.endswith(b"\n"):
                self.fail(f"Missing final newline: {relative}")
            text = data.decode("ascii", errors="replace")
            for line_number, line in enumerate(text.splitlines(), start=1):
                if line.endswith((" ", "\t")):
                    self.fail(f"Trailing whitespace: {relative}:{line_number}")
            if relative not in stale_exclusions:
                for stale in stale_patterns:
                    if stale in text:
                        self.fail(f"Stale identifier {stale} in {relative}")
                if "/Users/" in text or "C:\\Users\\" in text:
                    self.fail(f"User-specific absolute path in {relative}")

    def run(self) -> int:
        for error in self_check_gates():
            self.fail(error)
        for error in self_check_escalation():
            self.fail(error)
        self.validate_manifests()
        self.validate_skill()
        self.validate_escalation()
        self.validate_agents()
        self.validate_attribution()
        self.validate_markdown_links()
        self.validate_repository_files()
        self.validate_text_files()

        validate_script = self.root / "scripts/validate.sh"
        if validate_script.is_file() and not os.access(validate_script, os.X_OK):
            self.fail("scripts/validate.sh must be executable")

        if self.errors:
            for error in self.errors:
                print(f"ERROR: {error}", file=sys.stderr)
            print(f"StartBuilding validation failed with {len(self.errors)} error(s).", file=sys.stderr)
            return 1
        print("StartBuilding plugin is valid.")
        return 0


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate.py <plugin-root>", file=sys.stderr)
        return 2
    return Validation(Path(sys.argv[1]).resolve()).run()


if __name__ == "__main__":
    raise SystemExit(main())
