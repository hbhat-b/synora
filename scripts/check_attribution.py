"""Fail when application files contain AI attribution signatures."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    re.compile(r"generated\s+(by|with)\s+(claude|chatgpt|gpt-?\d|copilot|an?\s+ai)", re.I),
    re.compile(r"co-authored-by:\s*claude", re.I),
    re.compile(r"claude\s+(implementation|wrote|generated)", re.I),
    re.compile(r"\bai[- ]generated\b", re.I),
    re.compile(r"written\s+by\s+(claude|an?\s+ai)", re.I),
]
SCANNED_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".json", ".yml", ".yaml", ".toml"}
EXEMPT = {"scripts/check_attribution.py"}


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=root, capture_output=True, text=True, check=True,
    )
    findings: list[str] = []
    for relative in listing.stdout.splitlines():
        path = root / relative
        if relative in EXEMPT or path.suffix not in SCANNED_SUFFIXES or not path.is_file():
            continue
        if "lock" in path.name:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for number, line in enumerate(text.splitlines(), start=1):
            if any(pattern.search(line) for pattern in PATTERNS):
                findings.append(f"{relative}:{number}: {line.strip()[:120]}")
    if findings:
        print("AI attribution found:")
        print("\n".join(findings))
        return 1
    print("No AI attribution signatures found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
