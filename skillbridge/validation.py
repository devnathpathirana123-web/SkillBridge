"""Run a locally trusted assessor only when explicitly selected on this invocation."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .storage import digest, encode


class CheckedAdapter:
    def __init__(self, adapter, runner):
        self.adapter = adapter
        self.proposals = adapter.proposals
        self.runner = Path(runner).resolve() if runner else None
        self.identity = (
            hashlib.sha256(self.runner.read_bytes()).hexdigest() if runner else None
        )
        self.cache = {}

    def assess(self, files, tests):
        result = self.adapter.assess(files, tests)
        if not self.runner:
            return result
        key = digest(files)
        if key not in self.cache:
            code = self.runner.read_bytes()
            if hashlib.sha256(code).hexdigest() != self.identity:
                raise ValueError("Assessor changed")
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "trusted.py"
                path.write_bytes(code)
                try:
                    proc = subprocess.run(
                        [sys.executable, "-I", str(path)],
                        cwd=tmp,
                        input=encode(files),
                        capture_output=True,
                        check=False,
                        timeout=30,
                        env={"SystemRoot": os.environ["SystemRoot"]}
                        if os.name == "nt"
                        else {},
                    )
                except subprocess.TimeoutExpired:
                    raise ValueError("Assessment timed out")
                if proc.returncode:
                    raise ValueError("Assessment process failed")
                checks = json.loads(proc.stdout)
                if (
                    not isinstance(checks, dict)
                    or not checks
                    or any(type(v) != bool for v in checks.values())
                ):
                    raise ValueError(
                        "Assessor must return a nonempty JSON object of boolean results"
                    )
                self.cache[key] = checks
        checks = self.cache[key]
        result["tests"].extend({"test": k, "passed": v} for k, v in checks.items())
        result["fidelity"] = round(100 * sum(checks.values()) / len(checks))
        result["verification"] = "User-supplied checks only"
        result["coverage"] = f"{len(checks)} checks run, full contract coverage unknown"
        result["runner"] = self.identity
        return result
