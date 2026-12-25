import difflib
import html
import json

from .contract import extract


def diff(a, b):
    out = []
    for p in sorted(a.keys() | b.keys()):
        if a.get(p) == b.get(p):
            continue
        out.append("Changed " + p)
        out.extend(
            difflib.unified_diff(
                a.get(p, b"").decode(errors="replace").splitlines(True),
                b.get(p, b"").decode(errors="replace").splitlines(True),
                "a/" + p,
                "b/" + p,
            )
        )
    return "\n".join(out)


def report(name, original, files, version, assess):
    before = assess(original, version["tests"])
    after = assess(files, version["tests"])
    records = version["changes"]
    target = version["target"]
    summary = {
        "platform": version.get("platform", "codex"),
        "original": before["compatibility"],
        "requested": target,
        "achieved": after["compatibility"],
        "fidelity_on_assertions": after["fidelity"],
        "verification": after["verification"],
        "intensity": max([0] + [r["level"] for r in records]),
        "security": after["security"],
        "outcome": "Static target met"
        if after["compatibility"] >= target
        else "Target unmet",
    }
    return {
        "Summary": summary,
        "Original": before,
        "Converted": after,
        "Original contract": extract(original),
        "Converted contract": extract(files),
        "Saved validation": version.get("evidence", after),
        "Changes": records,
        "Diff": diff(original, files),
        "Rejected": version.get("rejected", []),
        "Limits": "Static ceiling 90. Agent behavior varies. Check dependencies, licenses and permissions manually. Unknown requirements are unverified.",
        "Recovery": [
            f"skillbridge revert {name} --original --export ./original",
            f"skillbridge revert {name} --initial",
            f"skillbridge switch {name} --profile balanced",
        ]
        + [f"skillbridge revert {name} --change {r['id']}" for r in records],
    }


def render(data, fmt):
    if fmt == "json":
        return json.dumps(data, indent=2)
    parts = [
        (k, v if isinstance(v, str) else json.dumps(v, indent=2))
        for k, v in data.items()
    ]
    if fmt == "html":
        return (
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>SkillBridge</title>'
            "<style>body{max-width:70ch;margin:auto;font:18px system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere}summary{padding:1em;cursor:pointer}</style><h1>SkillBridge</h1>"
            + "".join(
                f"<details open><summary>{html.escape(k)}</summary><pre>{html.escape(v)}</pre></details>"
                for k, v in parts
            )
            + "</html>"
        )
    return "# SkillBridge\n" + "".join(
        "\n## " + k + "\n\n    " + v.replace("\n", "\n    ") + "\n" for k, v in parts
    )
