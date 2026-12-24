import base64
import hashlib
import json
import os
import tempfile
from pathlib import Path


def read_tree(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected a real directory")
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise ValueError(f"Unsafe entry {p}")
        if p.is_file():
            files[p.relative_to(root).as_posix()] = p.read_bytes()
    if "SKILL.md" not in files:
        raise ValueError("Missing SKILL.md")
    return files


def encode(files):
    return json.dumps(
        {p: base64.b64encode(b).decode() for p, b in files.items()}, sort_keys=True
    ).encode()


def digest(files):
    return hashlib.sha256(encode(files)).hexdigest()


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def snapshot(root, files):
    key = digest(files)
    path = root / key
    if not path.exists():
        atomic(path, encode(files))
        path.chmod(0o400)
    load(root, key)
    return key


def load(root, key):
    data = (root / key).read_bytes()
    if hashlib.sha256(data).hexdigest() != key:
        raise ValueError("Snapshot integrity failure")
    return {p: base64.b64decode(b) for p, b in json.loads(data).items()}


def export(files, dest):
    if dest.exists() or dest.is_symlink():
        raise ValueError("Destination occupied")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "tree"
        for p, b in files.items():
            path = folder / p
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b)
        if read_tree(folder) != files:
            raise ValueError("Export mismatch")
        folder.rename(dest)
