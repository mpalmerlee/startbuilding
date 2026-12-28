#!/usr/bin/env python3

import json
import os
import re
import sys
from pathlib import Path

SKILLS = {
    "deliver": {
        "markers": (
            "`--manual`",
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/project-configuration.md",
            "./references/escalation.md",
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
            "`--manual`",
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/escalation.md",
            "startbuilding-pr-reviewer",
            "startbuilding:startbuilding-pr-reviewer",
        ),
    },
    "pr-resolve": {
        "markers": (
            "`--manual`",
            "./references/workflow-stages.md",
            "./references/artifact-contract.md",
            "./references/escalation.md",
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

INVOCATION_PHRASE = "Use only when the user explicitly invokes /startbuilding:{skill}"
STALE_NAMING_TABLE = "| VS Code and Copilot | Claude Code |"
NAMING_RULE_MARKER = "Never substitute a generic agent"

DELIVER_IMPLEMENTATION_STATUS = "Status: ready for review"
PR_RESOLVE_IMPLEMENTATION_STATUS = "Status: ready for delivery"
# (workflow, gating Implementer status, Implementer agent)
IMPLEMENTATION_GATES = (
    ("deliver", DELIVER_IMPLEMENTATION_STATUS, "agents/startbuilding-implementer.agent.md"),
    (
        "pr-resolve",
        PR_RESOLVE_IMPLEMENTATION_STATUS,
        "agents/startbuilding-pr-resolve-implementer.agent.md",
    ),
)
ENDING_PHRASE = "End with exactly one of:"
BLOCKED_STATUS = "Status: blocked"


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
    """Run the ending helper on synthetic text so a weakened helper fails validation."""
    status, other = "Status: ready for review", "Status: ready for delivery"

    def ending(*items: str) -> str:
        return ENDING_PHRASE + "\n\n" + "".join(f"- `{item}`\n" for item in items)

    cases = (
        ("correct ending", not ending_errors(ending(status, BLOCKED_STATUS), status)),
        ("third ending status",
         bool(ending_errors(ending(status, BLOCKED_STATUS, other), status))),
        ("ending names a different status",
         bool(ending_errors(ending(other, BLOCKED_STATUS), status))),
    )
    return [f"Validator self-check failed: {name}" for name, ok in cases if not ok]


MAX_LINE_LENGTH = 100


def long_line_errors(text: str) -> list[int]:
    """Return Markdown prose lines over MAX_LINE_LENGTH that could be wrapped.

    Frontmatter, fenced code, and table rows are exempt, as is a line whose only spaces sit
    inside inline code spans (such as a long command), since wrapping it would split the span.
    """
    lines = text.splitlines()
    skip_until = 0
    if lines and lines[0] == "---":
        skip_until = next((i for i in range(1, len(lines)) if lines[i] == "---"), 0) + 1
    found, in_fence = [], False
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if number <= skip_until or in_fence or stripped.startswith("|"):
            continue
        if len(line) > MAX_LINE_LENGTH and " " in re.sub(r"`[^`]*`", "", stripped):
            found.append(number)
    return found


def self_check_line_length() -> list[str]:
    """Run the line-length helper on synthetic text so a weakened helper fails validation."""
    long_prose = "word " * 25
    long_code = "   `" + "x " * 60 + "`."
    cases = (
        ("long prose line", long_line_errors(long_prose) == [1]),
        ("short prose line", not long_line_errors("word " * 10)),
        ("long line in fence", not long_line_errors("```text\n" + long_prose + "\n```")),
        ("long table row", not long_line_errors("| " + long_prose + " |")),
        ("long frontmatter", not long_line_errors("---\ndescription: " + long_prose + "\n---")),
        ("lone long code span", not long_line_errors(long_code)),
        ("prose after fence", long_line_errors("```\n```\n" + long_prose) == [3]),
    )
    return [f"Validator self-check failed: {name}" for name, ok in cases if not ok]


ESCALATION_START = "<!-- shared-escalation-core:start -->"
ESCALATION_END = "<!-- shared-escalation-core:end -->"
ESCALATION_FILES = (
    "skills/deliver/references/escalation.md",
    "skills/pr-review/references/escalation.md",
    "skills/pr-resolve/references/escalation.md",
)
ESCALATION_CORE_MARKERS = tuple(f"{n}. **" for n in range(1, 10))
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
            "planner": ("Status: awaiting approval", "## Acceptance criteria", "## Escalation"),
            "implementer": ("planApproval.artifact", DELIVER_IMPLEMENTATION_STATUS),
            "reviewer": ("Verdict: changes requested", "Verdict: ready for delivery", "## Escalation"),
            "coordinator": (
                "`--manual`",
                "autonomous mode",
                "manual mode",
                "config.json",
                "StartBuilding output carries no AI attribution",
            ),
            "committer": (
                "Never run `gh pr ready`",
                "no AI attribution",
                "Co-Authored-By",
                "## Decisions",
                "## Check visually",
                "gh auth status",
                "git add -A",
                "Status: delivered",
                "`gh pr create --draft`",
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
            "pr-reviewer": (
                "Status: findings ready",
                "## Escalation",
                "## Still-open existing comments",
                "## Verdict",
                "Verdict: ready to merge | changes needed",
                "Findings: <n> high, <n> medium, <n> low, <n> nit; <n> still-open blocking",
            ),
            "pr-review-coordinator": (
                "`--manual`",
                "autonomous mode",
                "manual mode",
                "config.json",
                "StartBuilding output carries no AI attribution",
            ),
            "pr-commenter": (
                "REQUEST_CHANGES",
                "no AI attribution",
                "Co-Authored-By",
                "approvedBy",
                "gh auth status",
                "Status: posted",
                "Status: posting blocked",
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
            "pr-resolve-coordinator": (
                "`--manual`",
                "autonomous mode",
                "manual mode",
                "config.json",
                "StartBuilding output carries no AI attribution",
            ),
            "pr-resolve-planner": ("Status: awaiting approval", "## Escalation", "`review-body`"),
            "pr-resolve-implementer": (
                "planApproval.artifact",
                "## Escalation",
                PR_RESOLVE_IMPLEMENTATION_STATUS,
            ),
            "pr-resolve-committer": (
                "no AI attribution",
                "Co-Authored-By",
                "gh auth status",
                "git add -A",
                "Status: delivered",
                "`review-body`",
                PR_RESOLVE_IMPLEMENTATION_STATUS,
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
            # Every specialist has a table row, and there is no per-client table.
            for role in GRAPHS[skill_name]["roles"][1:]:
                if f"| `startbuilding-{role}` |" not in body:
                    self.fail(f"Skill {skill_name} is missing table row for startbuilding-{role}")
            if STALE_NAMING_TABLE in body:
                self.fail(f"Skill {skill_name} still uses the per-client specialist table")
            if NAMING_RULE_MARKER not in body:
                self.fail(f"Skill {skill_name} is missing the specialist naming rule")

        # The Coordinator's gate and the Implementer's ending must name the same status lines.
        for workflow, status, agent in IMPLEMENTATION_GATES:
            stages = self.require_file(f"skills/{workflow}/references/workflow-stages.md")
            text = stages.read_text(encoding="utf-8") if stages.is_file() else ""
            for line in (status, BLOCKED_STATUS):
                if f"`{line}`" not in text:
                    self.fail(f"{workflow} workflow stages must gate on `{line}`")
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
            if path.suffix == ".md":
                for line_number in long_line_errors(text):
                    self.fail(
                        f"Markdown line over {MAX_LINE_LENGTH} columns: {relative}:{line_number}"
                    )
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
        for error in self_check_line_length():
            self.fail(error)
        self.validate_manifests()
        self.validate_skill()
        self.validate_escalation()
        self.validate_agents()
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
