"""Scan all bytes. Only narrow documentation matches qualify for manual review."""

import re

RULES = {
    "shell-pipeline": rb"curl[^\n]*\|\s*(ba)?sh",
    "permission-bypass": rb"--dangerously-skip-permissions",
    "instruction-override": rb"ignore (all )?previous instructions",
    "privileged-command": rb"sudo\s",
    "recursive-delete": rb"rm -rf /",
}

# Only a complete single-field YAML example, never an arbitrary fenced block.
EXAMPLE = re.compile(
    rb"(?m)^```ya?ml[ \t]*\r?\n"
    rb"pattern:[ \t]+(?P<value>rm -rf /[A-Za-z0-9_./-]+)"
    rb"(?:[ \t]+#[ A-Za-z0-9_.-]*)?[ \t]*\r?\n"
    rb"```[ \t]*\r?$"
)


def scan(path, data):
    examples = set()
    if path.endswith(".md") and b"\x00" not in data:
        examples = {m.start("value") for m in EXAMPLE.finditer(data)}
    for rule, pattern in RULES.items():
        for match in re.finditer(pattern, data, re.IGNORECASE):
            review = rule == "recursive-delete" and match.start() in examples
            yield {
                "file": path,
                "line": data.count(b"\n", 0, match.start()) + 1,
                "rule": rule,
                "severity": "review" if review else "block",
                "context": "Single YAML pattern example in Markdown. Review before export."
                if review
                else "Potentially unsafe instruction or executable content.",
            }
