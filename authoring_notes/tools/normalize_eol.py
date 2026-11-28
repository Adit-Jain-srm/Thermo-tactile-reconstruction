"""Convert every text file of the task folder to LF line endings (run after editing on Windows)."""

from __future__ import annotations

import sys
from pathlib import Path

from generate_dataset import TASK

TEXT_SUFFIXES = {".sh", ".py", ".md", ".toml", ".json", ".txt", ".csv", ".yml", ".yaml"}


def main() -> int:
    changed = 0
    for p in sorted(TASK.rglob("*")):
        if not p.is_file() or not (p.suffix in TEXT_SUFFIXES or p.name == "Dockerfile"):
            continue
        data = p.read_bytes()
        if b"\r\n" in data:
            p.write_bytes(data.replace(b"\r\n", b"\n"))
            changed += 1
            print(f"LF  {p.relative_to(TASK)}")
    print(f"{changed} file(s) normalised")
    return 0


if __name__ == "__main__":
    sys.exit(main())
