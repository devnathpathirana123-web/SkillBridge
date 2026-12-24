import re

FIELDS = {
    "purpose": "description:|purpose",
    "inputs": "input|argument",
    "outputs": "output|return",
    "workflows": "step|workflow|^#",
    "use_cases": "when|use case",
    "capabilities": "tool|capabil|bash|read|write",
    "side_effects": "delete|write|create|send",
    "security": "security|sandbox|secret|never|must not",
    "permissions": "permission|approv|consent|allow|deny",
    "dependencies": "require|install|depend|import ",
    "requirements": "must|required|always|shall",
    "licensing": "licen[cs]|copyright|attribution",
}


def extract(files):
    lines = files["SKILL.md"].decode().splitlines()
    result = {
        k: [s for s in lines if re.search(v, s, re.IGNORECASE)]
        for k, v in FIELDS.items()
    }
    result["licensing"] += [
        p for p in files if re.search("licen[cs]|copying|notice", p, re.IGNORECASE)
    ]
    result["unknown"] = [k for k, v in result.items() if not v]
    return result


def protect(files, path, old, new):
    if not old.strip() or not new.strip() or not path.endswith((".md", ".py", ".sh")):
        return False
    if re.search("license|copying|notice|security", path, re.IGNORECASE):
        return False
    pattern = "|".join(
        FIELDS[k] for k in ("security", "permissions", "licensing", "requirements")
    )
    text = files[path].decode()
    start = text.index(old)
    context = text[
        text.rfind("\n", 0, start) + 1 : (text + "\n").index("\n", start + len(old))
    ]
    return not re.search(
        pattern + "|prohibit|restrict|forbid|do not|don't|privilege",
        context + " " + new,
        re.IGNORECASE,
    )
