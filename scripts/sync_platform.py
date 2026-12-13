"""Copy the platform source into a client repo, or check that the copy is unchanged.

Usage: sync_platform.py PLATFORM_CHECKOUT CLIENT_REPO [--check]
"""

import json
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path

NOTICE = """# Cohort platform source (read-only copy)

Copied from https://github.com/JanardhanAIConsultant/platform at the tag in `VERSION`.
Do not edit anything here: CI fails if it differs from that tag. Customise in `app/` and `web/`.
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def export(source: Path, client: Path) -> None:
    """Replace client/platform with the library and UI source. No deployment files."""
    library = source / "packages" / "cohort_platform"
    ui = source / "frontend"
    target = client / "platform"
    project = tomllib.loads((library / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    shutil.rmtree(target, ignore_errors=True)
    _write(target / "README.md", NOTICE)
    _write(target / "VERSION", f"v{project['version']}\n")
    package = {
        "name": "@cohort/ui",
        "version": project["version"],
        "private": True,
        "type": "module",
        "exports": {".": "./src/index.ts"},
        "peerDependencies": json.loads((ui / "package.json").read_text(encoding="utf-8"))[
            "peerDependencies"
        ],
    }
    _write(target / "ui" / "package.json", json.dumps(package, indent=2) + "\n")
    skip = shutil.ignore_patterns("__pycache__", "*.egg-info")
    shutil.copytree(library / "src", target / "python" / "src", ignore=skip)
    shutil.copy(library / "pyproject.toml", target / "python" / "pyproject.toml")
    shutil.copytree(ui / "src" / "lib", target / "ui" / "src", ignore=skip)


def _files(root: Path) -> dict[str, bytes]:
    found = {}
    for path in root.rglob("*"):
        parts = path.relative_to(root).parts
        built = any(p == "__pycache__" or p.endswith(".egg-info") for p in parts)
        if path.is_file() and not built:
            found["/".join(parts)] = path.read_bytes()
    return found


def differences(source: Path, client: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as temp:
        export(source, Path(temp))
        expected = _files(Path(temp) / "platform")
    actual = _files(client / "platform")
    return sorted(n for n in expected.keys() | actual.keys() if expected.get(n) != actual.get(n))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) != 2:
        sys.exit(__doc__)
    source, client = Path(args[0]), Path(args[1])
    if "--check" not in sys.argv:
        export(source, client)
        print("platform/ updated")
    elif changed := differences(source, client):
        sys.exit("platform/ differs from the released source: " + ", ".join(changed))
    else:
        print("platform/ matches the released source")
