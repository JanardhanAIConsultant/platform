"""Fail if a wheel holds anything but cohort_platform modules and metadata."""

import re
import sys
import zipfile
from pathlib import Path

ALLOWED = re.compile(
    r"^(cohort_platform/(?:\w+/)*(?:\w+\.pyi?|py\.typed)"
    r"|cohort_platform-[\w.]+\.dist-info/[\w./-]+)$"
)


def unexpected(wheel: Path) -> list[str]:
    with zipfile.ZipFile(wheel) as archive:
        return sorted(n for n in archive.namelist() if not ALLOWED.match(n))


if __name__ == "__main__":
    wheels = [Path(a) for a in sys.argv[1:]]
    if not wheels:
        sys.exit("usage: check_wheel.py WHEEL...")
    bad = {w.name: unexpected(w) for w in wheels}
    for name, files in bad.items():
        print(name, "OK" if not files else f"unexpected: {files}")
    sys.exit(1 if any(bad.values()) else 0)
