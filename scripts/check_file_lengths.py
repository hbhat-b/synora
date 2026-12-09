"""Fail when a handwritten source file exceeds the maximum physical line count."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

MAX_LINES = 300
CHECKED_SUFFIXES = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".css",
    ".ps1",
    ".sh",
    ".yml",
    ".yaml",
    ".toml",
}
EXEMPT_NAMES = {
    "package-lock.json",
    "uv.lock",
    "pnpm-lock.yaml",
    "next-env.d.ts",
}
EXEMPT_PARTS = {
    "node_modules",
    ".next",
    ".venv",
    "migrations/versions",
    "src/lib/api/generated",
}


def repository_root() -> Path:
    return Path(__file__).resolve().parent.parent


def tracked_files(root: Path) -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return [path for path in root.rglob("*") if path.is_file()]
    return [root / line for line in result.stdout.splitlines() if line]


def is_exempt(path: Path, root: Path) -> bool:
    relative = path.relative_to(root).as_posix()
    if path.name in EXEMPT_NAMES:
        return True
    return any(part in relative for part in EXEMPT_PARTS)


def count_lines(path: Path) -> int:
    with path.open("rb") as handle:
        return sum(1 for _ in handle)


def find_violations(root: Path, limit: int) -> list[tuple[str, int]]:
    violations: list[tuple[str, int]] = []
    for path in tracked_files(root):
        if path.suffix not in CHECKED_SUFFIXES or not path.is_file():
            continue
        if is_exempt(path, root):
            continue
        lines = count_lines(path)
        if lines > limit:
            violations.append((path.relative_to(root).as_posix(), lines))
    return sorted(violations)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=MAX_LINES)
    args = parser.parse_args()
    root = repository_root()
    violations = find_violations(root, args.limit)
    if not violations:
        print(f"All source files are within {args.limit} lines.")
        return 0
    print(f"Files exceeding {args.limit} lines:")
    for name, lines in violations:
        print(f"  {name}: {lines}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
