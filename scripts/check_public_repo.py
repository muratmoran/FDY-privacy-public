#!/usr/bin/env python3
"""Reject files and high-confidence private data that must not be published."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_PREFIXES = (
    "paper/",
    "notes/",
    "docs/Articles/",
    "article/",
    "articles/",
    "manuscript/",
    "drafts/",
    "private/",
    "reviews/",
    "submissions/",
    ".venv/",
    ".vscode/",
    ".idea/",
    ".agents/",
    ".codex/",
    "models/generated/",
    "tests/bin/",
    "results/bin/",
    "results/logs/",
    "results/.cache/",
    "results/.matplotlib/",
    "results/baseline/",
    "verify/results/",
)

FORBIDDEN_SUFFIXES = (
    ".pdf",
    ".tex",
    ".bib",
    ".doc",
    ".docx",
    ".odt",
    ".rtf",
    ".key",
    ".pem",
    ".p12",
    ".pfx",
    ".pyc",
    ".pyo",
    ".aux",
    ".bbl",
    ".blg",
    ".fdb_latexmk",
    ".fls",
    ".log",
    ".out",
    ".synctex.gz",
)

FORBIDDEN_NAMES = {
    ".DS_Store",
    ".env",
    "Thumbs.db",
    "id_rsa",
    "id_ed25519",
    "texput.log",
}

TEXT_SUFFIXES = {
    "",
    ".c",
    ".cc",
    ".cfg",
    ".cpp",
    ".csv",
    ".h",
    ".hpp",
    ".ini",
    ".json",
    ".m",
    ".md",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}

# The checker contains these detection expressions as source code, so it is
# excluded from content scanning while remaining subject to path checks.
CONTENT_SCAN_EXCLUSIONS = {"scripts/check_public_repo.py"}

CONTENT_RULES = {
    "absolute user-home path": re.compile(
        r"(?:/Users/[^/\s]+|/home/[^/\s]+|[A-Za-z]:\\Users\\[^\\\s]+)"
    ),
    "private key block": re.compile(
        r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"
    ),
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "GitHub access token": re.compile(
        r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b|"
        r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"
    ),
    "OpenAI-style secret key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
}


def git_files(include_untracked: bool) -> list[str]:
    args = ["git", "ls-files", "-z"]
    if include_untracked:
        args.extend(["--cached", "--others", "--exclude-standard"])
    proc = subprocess.run(args, cwd=ROOT, capture_output=True, check=False)
    if proc.returncode != 0:
        message = proc.stderr.decode("utf-8", errors="replace").strip()
        raise SystemExit(f"unable to enumerate repository files: {message}")
    return sorted(
        path for path in proc.stdout.decode("utf-8").split("\0") if path
    )


def forbidden_path_reason(path: str) -> str | None:
    posix_path = PurePosixPath(path)
    if path.startswith(FORBIDDEN_PREFIXES):
        return "private or generated directory"
    if path.startswith("results/tmp"):
        return "temporary results directory"
    if posix_path.name in FORBIDDEN_NAMES:
        return "private or local-only filename"
    if posix_path.name.startswith(".env.") and posix_path.name != ".env.example":
        return "environment file"
    if path.endswith(FORBIDDEN_SUFFIXES):
        return "private or generated file type"
    if "__pycache__" in posix_path.parts or posix_path.name.endswith(".dSYM"):
        return "build cache or debug output"
    return None


def content_findings(path: str) -> list[str]:
    if path in CONTENT_SCAN_EXCLUSIONS:
        return []
    source = ROOT / path
    if source.suffix.lower() not in TEXT_SUFFIXES or not source.is_file():
        return []
    if source.stat().st_size > 2_000_000:
        return []
    try:
        text = source.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return []

    findings = []
    for label, pattern in CONTENT_RULES.items():
        match = pattern.search(text)
        if match:
            line = text.count("\n", 0, match.start()) + 1
            findings.append(f"{label} at line {line}")
    return findings


def main() -> int:
    include_untracked = "--include-untracked" in sys.argv[1:]
    paths = git_files(include_untracked)
    failures: list[str] = []

    for path in paths:
        reason = forbidden_path_reason(path)
        if reason:
            failures.append(f"{path}: {reason}")
            continue
        for finding in content_findings(path):
            failures.append(f"{path}: {finding}")

    if failures:
        print("Public-repository safety check failed:", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1

    scope = "tracked and untracked public candidates" if include_untracked else "tracked files"
    print(f"public_safety_status=pass ({len(paths)} {scope})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
