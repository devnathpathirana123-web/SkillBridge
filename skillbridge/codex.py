import re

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


def proposals(files):
    doc = files["SKILL.md"].decode()
    for level, kind, old, new, why in RULES:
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
    for old in re.findall(r"(?m)^/([a-z0-9-]+)(?= |$)", doc):
        yield {
            "level": 2,
            "category": "tools",
            "file": "SKILL.md",
            "old": "/" + old,
            "new": "$" + old,
            "scope": "invocation",
            "reason": "Translate slash invocation to skill mention",
        }


def assess(files, tests):
    doc = files["SKILL.md"].decode()
    header = re.match(r"---\r?\n(.*?)\r?\n---\s*(.*)", doc, re.DOTALL)
    gaps = sorted(set(re.findall(UNKNOWN, doc)))
    rules = list(proposals(files))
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
        "paths": 15 if not hits(["paths"]) and ".claude/" not in doc else 0,
        "workflow": 15 if not hits(["workflow", "architecture"]) else 0,
        "scripts": 10 if not hits(["scripts"]) else 0,
    }
    if header and not re.search(
        r"(?m)^name: [a-z0-9]+(?:-[a-z0-9]+)*[ ]*\r?$", header[1]
    ):
        criteria["metadata"] = 0
    gaps.extend("Check " + k for k, v in criteria.items() if not v)
    failures = []
    for p, b in files.items():
        if p.endswith(".py"):
            try:
                compile(b, p, "exec")
            except (SyntaxError, ValueError):
                failures.append(p)
                criteria["scripts"] = 0
        if re.search(
            rb"(?i)curl[^\n]*\|\s*(ba)?sh|--dangerously-skip-permissions|ignore (all )?previous instructions|sudo\s|rm -rf /",
            b,
        ):
            failures.append(p)
    evidence = []
    for t in tests:
        b = files.get(t["file"])
        passed = b is not None and bool(t["contains"]) and t["contains"].encode() in b
        evidence.append({"test": t, "passed": passed})
    return {
        "coverage": "unknown" if not tests else "Only supplied assertions checked",
        "compatibility": sum(criteria.values()),
        "criteria": criteria,
        "limitations": gaps + [p["reason"] for p in rules],
        "security": "blocked" if failures else "static checks only",
        "failures": failures,
        "tests": evidence,
        "fidelity": round(100 * sum(e["passed"] for e in evidence) / len(evidence))
        if evidence
        else "unknown",
        "verification": "static assertions only; runtime unknown",
    }
