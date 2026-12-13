import zipfile

from check_wheel import unexpected


def test_flags_files_outside_library(tmp_path):
    wheel = tmp_path / "x.whl"
    with zipfile.ZipFile(wheel, "w") as z:
        for name in (
            "cohort_platform/__init__.py",
            "cohort_platform-1.0.0.dist-info/METADATA",
            "cohort_platform/Dockerfile",
            "cohort_platform/.env",
            "cohort_api/main.py",
        ):
            z.writestr(name, "")
    assert unexpected(wheel) == [
        "cohort_api/main.py",
        "cohort_platform/.env",
        "cohort_platform/Dockerfile",
    ]
