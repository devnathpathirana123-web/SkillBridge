import re
from datetime import datetime, timezone
from fnmatch import fnmatch

from .contract import protect
from .storage import digest

PROFILES = {
    "preservation": 25,
    "minimal": 50,
    "balanced": 75,
    "aggressive": 95,
    "maximum": 100,
}


def valid(score):
    return not score["failures"] and all(t["passed"] for t in score["tests"])


def apply(files, patch):
    path, old, new = (patch[k] for k in ("file", "old", "new"))
    if path not in files or old.encode() not in files[path]:
        return
    if patch["category"] != "metadata" and not protect(files, path, old, new):
        return
    text = files[path].decode()
    if patch["category"] != "metadata" and text.count(old) != 1:
        if "\n" in old or "\r" in old:
            return
        # Protect every affected line when a token occurs multiple times.
        if any(
            not protect({path: line.encode()}, path, old, new)
            for line in text.splitlines()
            if old in line
        ):
            return
    if patch.get("scope") == "invocation":
        pattern = r"(?m)^" + re.escape(old) + r"(?= |\r?$)"
        updated, count = re.subn(pattern, lambda _: new, text)
        if not count:
            return
        return {**files, path: updated.encode()}
    return {**files, path: text.replace(old, new).encode()}


def optimize(files, adapter, settings, history):
    result = []
    score = adapter.assess(files, settings.tests)
    rejected = set()
    for _ in range(settings.iterations):
        if score["compatibility"] >= settings.target:
            break
        options = []
        for p in list(adapter.proposals(files)) + settings.patches:
            path = p["file"]
            kind = p["category"]
            if settings.select and kind not in settings.select:
                continue
            if (
                p["level"] > settings.limit
                or kind in settings.disable
                or any(fnmatch(path, s) or s in p["old"] for s in settings.preserve)
            ):
                continue
            if kind == "metadata" and any(
                s in files[path].decode() for s in settings.preserve
            ):
                continue
            if kind == "dependencies" and not settings.dependencies:
                continue
            trial = apply(files, p)
            if not trial or trial == files:
                rejected.add(p["reason"])
                continue
            after = adapter.assess(trial, settings.tests)
            gain = after["compatibility"] - score["compatibility"]
            if (
                not valid(after)
                or gain < 0
                or (
                    gain == 0 and len(after["limitations"]) >= len(score["limitations"])
                )
            ):
                rejected.add(p["reason"])
                continue
            cost = p["level"], len(p["old"]) + len(p["new"])
            rank = (after["compatibility"] < settings.target, cost, -gain)
            options.append((rank, p, trial, after, gain))
        if not options:
            break
        _, p, trial, after, gain = min(options, key=lambda item: item[0])
        path = p["file"]
        prior = history + result
        key = f"T-{settings.offset + len(result) + 1:03}"
        deps = [
            r["id"]
            for r in prior
            if r["file"] == path and (r["new"] in p["old"] or p["old"] in r["new"])
        ]
        lines = [
            i
            for i, line in enumerate(files[path].decode().splitlines(True), 1)
            if (
                line.split(" ")[0].rstrip("\r\n") == p["old"]
                if p.get("scope") == "invocation"
                else p["old"] in line
            )
        ]
        result.append(
            dict(
                **p,
                id=key,
                time=datetime.now(timezone.utc).isoformat(),
                lines=lines,
                depends=deps,
                expected_gain=gain,
                measured_gain=gain,
                before=digest(files),
                after=digest(trial),
                evidence=after,
                impact="Runtime equivalence unknown. Review changed instructions and permissions.",
                technical="Replace command at line start"
                if p.get("scope") == "invocation"
                else "Literal UTF-8 replacement of all matches",
                reversible=True,
                undo=f"revert --change {key}",
            )
        )
        files, score = trial, after
    return files, result, sorted(rejected)


def reverse(original, records, key, cascade):
    removed = {key}
    if not any(r["id"] == key for r in records):
        raise ValueError("Unknown active change")
    for r in records:
        if removed.intersection(r["depends"]):
            removed.add(r["id"])
    if len(removed) > 1 and not cascade:
        raise ValueError(f"Dependent changes {sorted(removed)} require --cascade")
    kept = []
    for r in records:
        if r["id"] in removed:
            continue
        trial = apply(original, r)
        if not trial:
            raise ValueError("Cannot replay safely. Use revert --initial")
        original = trial
        kept.append(r)
    return original, kept
