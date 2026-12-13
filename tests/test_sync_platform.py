import json

import pytest
from sync_platform import differences, export


@pytest.fixture
def source(tmp_path):
    files = {
        "packages/cohort_platform/pyproject.toml": '[project]\nversion = "2.0.0"\n',
        "packages/cohort_platform/src/cohort_platform/__init__.py": "x = 1\n",
        "packages/cohort_platform/src/cohort_platform/__pycache__/a.pyc": "junk",
        "frontend/package.json": json.dumps({"peerDependencies": {"react": "^19"}}),
        "frontend/src/lib/index.ts": "export {};\n",
        "deploy/Dockerfile": "FROM x\n",
    }
    for name, text in files.items():
        path = tmp_path / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path / "source"


def test_export_holds_runtime_and_ui_source_only(source, tmp_path):
    dest = tmp_path / "client"
    export(source, dest)
    copied = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert copied == [
        "platform/README.md",
        "platform/VERSION",
        "platform/python/pyproject.toml",
        "platform/python/src/cohort_platform/__init__.py",
        "platform/ui/package.json",
        "platform/ui/src/index.ts",
    ]
    assert (dest / "platform/VERSION").read_text() == "v2.0.0\n"
    assert differences(source, dest) == []


@pytest.mark.parametrize("name", ["python/src/cohort_platform/__init__.py", "python/new.py"])
def test_edits_and_additions_are_detected(source, tmp_path, name):
    export(source, tmp_path / "client")
    (tmp_path / "client/platform" / name).write_text("changed")
    assert differences(source, tmp_path / "client") == [name]


def test_deletions_are_detected_and_export_replaces_the_folder(source, tmp_path):
    dest = tmp_path / "client"
    export(source, dest)
    (dest / "platform/ui/src/index.ts").unlink()
    (dest / "platform/stale.py").write_text("old")
    assert differences(source, dest) == ["stale.py", "ui/src/index.ts"]
    export(source, dest)
    assert differences(source, dest) == []
