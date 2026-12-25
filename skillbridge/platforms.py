"""Agent Skills clients, their project layouts and invocation syntax."""

import re
from dataclasses import dataclass
from pathlib import Path

from . import storage


@dataclass(frozen=True)
class Platform:
    name: str
    directory: str
    invocation: str
    shell: str
    read: str

    def proposals(self, files):
        from .codex import proposals

        return proposals(files, self)

    def assess(self, files, tests):
        from .codex import assess

        return assess(files, tests, self)

    def destination(self, project, files):
        doc = files["SKILL.md"].decode()
        header = re.match(r"---\r?\n(.*?)\r?\n---(?:\r?\n|$)", doc, re.DOTALL)
        if not header:
            raise ValueError("Project export requires skill frontmatter")
        names = re.findall(
            r"^name:[ \t]+([a-z0-9]+(?:-[a-z0-9]+)*)[ \t]*\r?$", header[1], re.MULTILINE
        )
        if (
            len(names) != 1
            or len(names[0]) > 64
            or not re.search(r"^description:[ \t]+\S", header[1], re.MULTILINE)
        ):
            raise ValueError(
                "Expected a plain skill name and description in frontmatter"
            )
        storage.validate_path(names[0])
        root = Path(project).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Choose an existing project folder")
        for segment in (self.directory, "skills"):
            root = root / segment
            root.mkdir(exist_ok=True)
            if storage.is_link(root) or not root.is_dir():
                raise ValueError("Refusing linked skills directory")
        return root / names[0]


PLATFORMS = {
    "codex": Platform("codex", ".agents", "${name}", "shell command", "read file"),
    "cursor": Platform(
        "cursor", ".cursor", "/{name}", "Cursor terminal", "Cursor file reader"
    ),
    "gemini": Platform(
        "gemini", ".gemini", "Use the {name} skill", "run_shell_command", "read_file"
    ),
}
