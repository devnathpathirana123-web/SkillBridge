import re

from .platforms import PLATFORMS
from .security import scan

# Each rule is also a detector, independent of the selected profile.
RULES = [
    (1, "metadata", "\r\n", "\n", "Normalize line endings"),
    (
        2,
        "tools",
        "`Bash`",
        "`shell command`",
        "Describe shell execution in portable terms",
    ),
    (2, "tools", "`Read`", "`read file`", "Describe file access in portable terms"),
    (2, "paths", "${CLAUDE_PLUGIN_ROOT}/", "./", "Use a skill-relative path"),
    (
        3,
        "workflow",
        "Use TodoWrite",
        "Maintain a Markdown checklist",
        "Keep a portable task list",
    ),
    (
        4,
        "native",
        "Use AskUserQuestion",
        "Ask the user in chat and wait for a reply",
        "Use conversational clarification",
    ),
    (
        5,
        "architecture",
        "Use TaskList to track progress",
        "Track progress in a numbered checklist in chat and update it after each step",
        "Emulate progress tracking in chat",
    ),
]
UNKNOWN = r"Claude Code|\b(?:Task|TodoWrite|AskUserQuestion|TaskList|WebFetch|Glob|Grep|Edit|Write)\b|\.claude/|CLAUDE_|allowed-tools:|hooks:|mcp__"


def missing_resources(files, doc):
    paths = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\s`\"\'()<>]*)", doc)
    return sorted(
        {
            path or "(unspecified)"
            for path in paths
            if not path
            or not any(p == path or p.startswith(path.rstrip("/") + "/") for p in files)
        }
    )


def proposals(files, platform=PLATFORMS["codex"]):
    doc = files["SKILL.md"].decode()
    for level, kind, old, new, why in RULES:
        if kind == "paths" and missing_resources(files, doc):
            continue
        if old == "`Bash`":
            new = f"`{platform.shell}`"
        elif old == "`Read`":
            new = f"`{platform.read}`"
        if old in doc:
            yield {
                "level": level,
                "category": kind,
                "file": "SKILL.md",
                "old": old,
                "new": new,
                "reason": why,
            }
    for path, b in files.items():
        if path.endswith(".py") and b.startswith(b"#!/usr/bin/python3\n"):
            yield {
                "level": 3,
                "category": "scripts",
                "file": path,
                "old": "#!/usr/bin/python3",
                "new": "#!/usr/bin/env python3",
                "reason": "Resolve Python 3 through PATH",
            }
    if platform.name == "cursor":
        return
    for old in re.findall(r"(?m)^/([a-z0-9-]+)(?= |\r?$)", doc):
        if not re.search(r"(?m)^name:[ \t]+" + re.escape(old) + r"[ \t]*\r?$", doc):
            continue
        yield {
            "level": 2,
            "category": "tools",
            "file": "SKILL.md",
            "old": "/" + old,
            "new": platform.invocation.format(name=old),
            "scope": "invocation",
            "reason": f"Use {platform.name} skill invocation syntax",
        }


def assess(files, tests, platform=PLATFORMS["codex"]):
    doc = files["SKILL.md"].decode()
    header = re.match(r"---\r?\n(.*?)\r?\n---\s*(.*)", doc, re.DOTALL)
    gaps = sorted(set(re.findall(UNKNOWN, doc)))
    missing = missing_resources(files, doc)
    gaps.extend("Missing plugin resource: " + path for path in missing)
    rules = list(proposals(files, platform))
    hits = lambda kinds: [p["reason"] for p in rules if p["category"] in kinds]
    criteria = {
        "metadata": 20
        if header
        and all(
            re.search("^" + k + r":\s*\S", header[1], re.MULTILINE)
            for k in ("name", "description")
        )
        and "\r" not in doc
        else 0,
        "body": 10 if header and header[2].strip() else 0,
        "tools": 20 if not gaps and not hits(["tools", "native"]) else 0,
        "paths": 15
        if not missing and not hits(["paths"]) and ".claude/" not in doc
        else 0,
        "workflow": 15 if not hits(["workflow", "architecture"]) else 0,
        "scripts": 10 if not hits(["scripts"]) else 0,
    }
    if header and not re.search(
        r"(?m)^name: [a-z0-9]+(?:-[a-z0-9]+)*[ ]*\r?$", header[1]
    ):
        criteria["metadata"] = 0
    gaps.extend("Check " + k for k, v in criteria.items() if not v)
    failures = []
    findings = []
    for p, b in files.items():
        if p.endswith(".py"):
            try:
                compile(b, p, "exec")
            except (SyntaxError, ValueError):
                failures.append(p)
                criteria["scripts"] = 0
        matches = list(scan(p, b))
        findings.extend(matches)
        if any(item["severity"] == "block" for item in matches):
            failures.append(p)
    evidence = []
    for t in tests:
        b = files.get(t["file"])
        passed = b is not None and bool(t["contains"]) and t["contains"].encode() in b
        evidence.append({"test": t, "passed": passed})
    return {
        "platform": platform.name,
        "project_folder": platform.directory + "/skills",
        "coverage": "unknown" if not tests else "Only supplied assertions checked",
        "compatibility": sum(criteria.values()),
        "criteria": criteria,
        "limitations": gaps + [p["reason"] for p in rules],
        "security": "blocked"
        if failures
        else "review required"
        if findings
        else "static checks only",
        "findings": findings,
        "failures": failures,
        "tests": evidence,
        "fidelity": round(100 * sum(e["passed"] for e in evidence) / len(evidence))
        if evidence
        else "unknown",
        "verification": "static assertions only; runtime unknown",
    }
