import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import storage
from .contract import extract
from .engine import PROFILES, optimize, reverse, valid
from .locking import exclusive_lock
from .platforms import PLATFORMS
from .report import diff, render, report
from .validation import CheckedAdapter


def arguments(argv):
    p = argparse.ArgumentParser(prog="skillbridge")
    p.add_argument(
        "action",
        choices=[
            "import",
            "maximize",
            "compare",
            "history",
            "explain",
            "revert",
            "switch",
            "verify",
            "report",
            "export",
            "save",
        ],
    )
    p.add_argument("skill", nargs="?")
    for flag in [
        "all",
        "dry-run",
        "original",
        "initial",
        "cascade",
        "dependencies",
        "approve-each",
    ]:
        p.add_argument("--" + flag, action="store_true")
    for flag in [
        "reviewed-snapshot",
        "runner",
        "config",
        "change",
        "from",
        "to",
        "export",
        "approve",
        "tests",
        "patches",
    ]:
        p.add_argument("--" + flag)
    p.add_argument("--format", choices=["json", "html", "md"], default="json")
    p.add_argument("--platform", choices=PLATFORMS)
    p.add_argument(
        "--project", help="Export to the selected platform's skills directory"
    )
    p.add_argument("--target", type=int)
    p.add_argument("--iterations", type=int, default=20)
    p.add_argument("--profile", choices=PROFILES)
    p.add_argument("--limit", type=int, default=5)
    for flag in ["disable", "preserve", "select"]:
        p.add_argument("--" + flag, action="append", default=[])
    cfg = p.parse_args(argv).config
    if cfg:
        config = json.loads(Path(cfg).read_text(encoding="utf-8-sig"))
        if set(config) - {
            "target",
            "platform",
            "iterations",
            "profile",
            "limit",
            "disable",
            "preserve",
            "approve_each",
        }:
            p.error("Unsupported configuration key")
        p.set_defaults(**config)
    a = p.parse_args(argv)
    if a.platform is not None and a.platform not in PLATFORMS:
        p.error("Unknown platform")
    if a.project and (a.action != "export" or a.export or a.original):
        p.error(
            "Use --project only for a working export, without --export or --original"
        )
    if a.all and (a.skill or a.action != "maximize") or not (a.all or a.skill):
        p.error("Provide a skill or maximize --all")
    if a.target is None:
        if not a.profile and a.action in ("maximize", "switch"):
            if not a.dry_run:
                p.error("Select --profile " + str(PROFILES) + " or --target 0..100")
            a.profile = "balanced"
        a.target = PROFILES.get(a.profile, 0)
    if not 0 <= a.target <= 100 or not 1 <= a.limit <= 5 or a.iterations < 0:
        p.error("Invalid target, limit or iterations")
    profile = next(k for k, v in PROFILES.items() if v >= a.target)
    a.profile = a.profile or profile
    a.limit = min(a.limit, list(PROFILES).index(a.profile) + 1)
    a.tests = (
        json.loads(Path(a.tests).read_text(encoding="utf-8-sig")) if a.tests else None
    )
    a.patches = (
        json.loads(Path(a.patches).read_text(encoding="utf-8-sig")) if a.patches else []
    )
    for patch in a.patches:
        if set(patch) != {"file", "old", "new", "category", "reason"} or patch[
            "category"
        ] not in ("architecture", "dependencies", "scripts", "workflow", "native"):
            p.error("Invalid proposed patch")
        patch["level"] = 5
        if (
            not all(
                isinstance(patch[k], str) and patch[k].strip()
                for k in ("old", "new", "file", "reason")
            )
            or "\n" in patch["old"]
            or "\n" in patch["new"]
        ):
            p.error("Only nonempty single-line semantic edits supported")
        if patch["file"].endswith((".py", ".sh")) and "scripts" in a.disable:
            p.error("Script edits disabled")
        if set(a.disable) & {"architecture", "workflow", "native"}:
            p.error("Custom patches require unrestricted semantic review")
    return a


def run(root, name, a):
    if not re.fullmatch("[A-Za-z0-9_-]+", name):
        raise ValueError("Use a simple skill directory name")

    db = root / name
    index = db / "versions.json"
    versions = (
        []
        if a.action == "import"
        else json.loads(index.read_text(encoding="utf-8-sig"))
    )
    previous = versions[-1].get("platform", "codex") if versions else "codex"
    platform = PLATFORMS[a.platform or previous]
    changing = platform.name != previous
    if changing and a.action not in ("import", "maximize", "switch"):
        raise ValueError(
            "Select the platform with maximize or switch and approve the preview before export"
        )
    adapter = CheckedAdapter(platform, a.runner)
    if a.action == "import":
        src = Path(a.skill).resolve()
        if index.exists() or root.resolve().is_relative_to(src):
            raise ValueError("Already imported or nested storage")
        if adapter.runner and adapter.runner.is_relative_to(src):
            raise ValueError("The assessor must be outside the imported package")
        original = storage.read_tree(src)
        extract(original)
        db.mkdir(exist_ok=True)
        key = storage.snapshot(db, original)
        initial = {
            "platform": platform.name,
            "id": "v1",
            "parent": None,
            "hash": key,
            "base": key,
            "changes": [],
            "tests": a.tests or [],
            "target": 0,
            "profile": "initial",
            "action": "import",
        }
        initial["runner"] = adapter.identity
        initial["evidence"] = adapter.assess(original, initial["tests"])
        storage.atomic(index, json.dumps([initial]).encode())
        print(
            render(report(name, original, original, initial, adapter.assess), a.format)
        )
        return
    for v in versions:
        v.setdefault("platform", "codex")
    lookup = {v["id"]: v for v in versions}
    current = versions[-1]
    if (
        current.get("runner")
        and current["runner"] != adapter.identity
        and a.action not in ("history", "explain", "report", "compare")
        and not (a.action == "revert" and a.original)
    ):
        raise ValueError("Provide the same trusted --runner used for validation")
    get = lambda v: storage.load(db, v["hash"])
    files = get(current)
    original = get(versions[0])
    if a.action == "history":
        print(
            json.dumps(
                [
                    {
                        k: v[k]
                        for k in (
                            "id",
                            "hash",
                            "parent",
                            "profile",
                            "action",
                            "platform",
                        )
                    }
                    for v in versions
                ],
                indent=2,
            )
        )
        return
    if a.action == "compare":
        print(diff(get(lookup[a.__dict__["from"]]), get(lookup[a.to])))
        return
    if a.action == "verify":
        for v in versions:
            get(v)
        score = adapter.assess(files, current["tests"])
        score["snapshot"] = storage.digest(files)
        print(json.dumps(score, indent=2))
        if not valid(score):
            raise ValueError("Validation failed")
        return
    if a.action in ("report", "explain"):
        data = report(name, original, files, current, adapter.assess)
        if a.change:
            data = {r["id"]: r for r in current["changes"] if r["id"] == a.change}
            if not data:
                raise ValueError("Unknown active change")
        print(render(data, a.format))
        return
    if a.action == "export" or (a.action == "revert" and a.original):
        if not a.export and not a.project:
            raise ValueError("Specify --export NEW_DIRECTORY")
        if not a.original:
            score = adapter.assess(files, current["tests"])
            if not valid(score):
                raise ValueError("Blocked. Only original archival export permitted")
            if score["findings"] and a.reviewed_snapshot != storage.digest(files):
                raise ValueError(
                    "Inspect findings with verify before exporting. After review add --reviewed-snapshot "
                    + storage.digest(files)
                )
        dest = platform.destination(a.project, files) if a.project else Path(a.export)
        storage.export(original if a.original else files, dest)
        if a.project:
            print(json.dumps({"platform": platform.name, "path": str(dest)}))
        return
    if a.tests is not None:
        a.tests = current["tests"] + [t for t in a.tests if t not in current["tests"]]
    a.tests = current["tests"] if a.tests is None else a.tests
    records = current["changes"]
    base = current["base"]
    rejected = []
    added = []
    if a.action == "revert":
        a.profile = current["profile"]
        a.target = current["target"]
        if a.initial:
            trial, records, base = original, [], versions[0]["hash"]
        else:
            trial, records = reverse(
                storage.load(db, base), records, a.change, a.cascade
            )
    elif a.action == "save":
        trial = storage.read_tree(Path(a.skill))
        old_contract, new_contract = extract(original), extract(trial)
        for field in ("security", "licensing", "permissions", "requirements"):
            if not set(old_contract[field]).issubset(new_contract[field]):
                raise ValueError("Missing protected contract terms: " + field)
        for path, b in original.items():
            if path not in trial or (
                re.search("licen[cs]|copying|notice", path, re.IGNORECASE)
                and trial[path] != b
            ):
                raise ValueError("Missing resource or changed license")
        base = storage.digest(trial)
        records = []
        a.profile = "custom"
    else:
        if a.patches and not adapter.identity:
            raise ValueError("Semantic patches require an independent --runner")
        start = files
        if a.action == "switch" or changing:
            start, records, base = original, [], versions[0]["hash"]
        a.offset = max([0] + [int(r["id"][2:]) for v in versions for r in v["changes"]])
        trial, added, rejected = optimize(start, adapter, a, records)
        records = records + added
    key = storage.digest(trial)
    version = {
        "platform": platform.name,
        "id": f"v{len(versions) + 1}",
        "parent": current["id"],
        "hash": key,
        "base": base,
        "changes": records,
        "tests": a.tests,
        "target": a.target,
        "profile": a.profile,
        "rejected": rejected,
        "action": a.action,
        "runner": adapter.identity,
    }
    data = report(name, original, trial, version, adapter.assess)
    version["evidence"] = data["Converted"]
    data["Pending diff"] = diff(files, trial)
    import hashlib

    token = hashlib.sha256(
        json.dumps(
            [
                name,
                platform.name,
                current["id"],
                current["hash"],
                key,
                a.tests,
                adapter.identity,
                [r["id"] for r in records],
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    data["Approval"] = token
    print(render(data, a.format))
    if not valid(data["Converted"]):
        raise ValueError("Security or regression check failed")
    if (
        a.dry_run
        or not a.approve
        or not changing
        and files == trial
        and records == current["changes"]
        and a.tests == current["tests"]
        and adapter.identity == current.get("runner")
    ):
        return
    if a.approve != token:
        raise ValueError("Stale preview. Review again")
    if a.approve_each:
        for r in added:
            if input(f"Approve {r['id']} {r['reason']}? [y/N] ") != "y":
                raise ValueError("Cancelled, no changes saved")
    storage.snapshot(db, trial)
    storage.atomic(index, json.dumps(versions + [version]).encode())


def main(argv=None):
    try:
        if os.name == "nt" and argv is None and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        a = arguments(argv)
        root = Path(os.getenv("SKILLBRIDGE_HOME", Path.home() / ".skillbridge"))
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        with exclusive_lock(root / "lock"):
            names = (
                sorted(p.parent.name for p in root.glob("*/versions.json"))
                if a.all
                else [Path(a.skill).name]
            )
            for name in names:
                run(root, name, argparse.Namespace(**vars(a)))
    except (ValueError, KeyError, OSError, TypeError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
