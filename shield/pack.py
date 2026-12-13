#!/usr/bin/env python3
"""Pack a git repository into one text for a long-context model (SubQ Savant, 4M tokens).

Why a dedicated packer: the text leaves for a third-party server (SubQ terms: retained up to 60 days, not trained on),
so secrets must be cut out BEFORE sending, not "hoped to be absent". Secret-store files
are not read at all, and key-like strings are replaced by a label. The redaction report is printed to stderr.

    pack.py <repo> --out pack.txt [--include src/ --include tools/] [--max-tokens 3500000]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

CHARS_PER_TOKEN = 3.4  # measured on a mixed TS/Python code base
DEFAULT_MAX_TOKENS = 3_500_000  # the 4M window is shared by input and output: leave headroom for reasoning and the answer
MAX_FILE_BYTES = 400_000  # generated giants (i18n, themes) eat the window and carry no logic

TEXT_EXT = {".ts", ".tsx", ".js", ".mjs", ".cjs", ".py", ".sh", ".md", ".json", ".yml", ".yaml", ".toml", ".sql", ".css", ".html"}
SECRET_FILE = re.compile(r"(^|/)(\.env[^/]*|.*KEYS\.md|.*secret[^/]*|.*credential[^/]*|\.cred/.*|.*\.pem|.*\.key|id_[a-z0-9]+|.*token[^/]*\.json|auth\.json)$", re.I)
SECRET_VALUE = [
    re.compile(r"\b(sk|pk|rk)[-_](live|test|proj|ant)?[-_]?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b"),  # Telegram bot token
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
]
# Assignments such as password = "...": keep the variable name, the model needs it to understand the code.
ASSIGNED_SECRET = re.compile(r"(?i)((?:api[_-]?key|secret|password|passwd|token|bearer)\s*[:=]\s*['\"])[^'\"\s]{12,}(['\"])")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE = re.compile(r"(?<![\w.])\+\d[\d \-]{8,14}\d\b")


def git_files(repo: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(repo), "ls-files"], check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def redact(text: str, counts: dict[str, int]) -> str:
    for rx in SECRET_VALUE:
        text, n = rx.subn("[REDACTED]", text)
        counts["secret"] += n
    text, n = ASSIGNED_SECRET.subn(r"\1[REDACTED]\2", text)
    counts["secret"] += n
    text, n = EMAIL.subn("[EMAIL]", text)
    counts["email"] += n
    text, n = PHONE.subn("[PHONE]", text)
    counts["phone"] += n
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--include", action="append", default=[], help="path prefix; may be repeated")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    args = ap.parse_args()

    counts = {"secret": 0, "email": 0, "phone": 0, "skipped_secret_file": 0, "skipped_big": 0, "files": 0}
    parts: list[str] = []
    for rel in git_files(args.repo):
        if args.include and not any(rel.startswith(p) for p in args.include):
            continue
        if Path(rel).suffix.lower() not in TEXT_EXT:
            continue
        if SECRET_FILE.search(rel):
            counts["skipped_secret_file"] += 1
            continue
        path = args.repo / rel
        if not path.is_file():
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            counts["skipped_big"] += 1
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        parts.append(f"\n===== FILE: {rel} =====\n{redact(body, counts)}")
        counts["files"] += 1

    text = "".join(parts)
    tokens = int(len(text) / CHARS_PER_TOKEN)
    if tokens > args.max_tokens:
        print(f"pack: {tokens:,} tokens exceed the limit {args.max_tokens:,}; narrow --include", file=sys.stderr)
        return 2
    args.out.write_text(text, encoding="utf-8")
    print(f"pack: {counts['files']} files, ~{tokens:,} tokens -> {args.out}", file=sys.stderr)
    print(f"pack: redacted secrets {counts['secret']}, emails {counts['email']}, phones {counts['phone']}; "
          f"skipped secret files {counts['skipped_secret_file']}, large files {counts['skipped_big']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
