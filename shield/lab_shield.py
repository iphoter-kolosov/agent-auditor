"""Standard Savant rules and the mandatory rescan of the final text on disk."""
from __future__ import annotations

import codecs
import logging
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from detect_secrets.core.scan import scan_file
from detect_secrets.plugins.high_entropy_strings import (
    Base64HighEntropyString,
    HexHighEntropyString,
)
from detect_secrets.settings import default_settings

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pack as legacy

PHONE = re.compile(r"(?<![\w.])(?!(?:19|20)\d\d[-./]\d\d[-./]\d\d\b)"
                   r"(?:\+?\d{1,3}[ .\u00a0\u202f-]?)?(?:\(\d{2,4}\)|\d{2,4})"
                   r"[ .\u00a0\u202f-]?\d{2,4}(?:[ .\u00a0\u202f-]?\d{2,4}){1,2}(?!\w)")
PEM = re.compile(r"-----BEGIN ([A-Z0-9 -]*(?:PRIVATE|SECRET) KEY(?: BLOCK)?)-----"
                 r".*?(?:-----END \1-----|\Z)", re.DOTALL)
BARE = re.compile(r"[A-Za-z0-9/_+\-]{24,}={0,2}")
HEX = re.compile(r"[0-9A-Fa-f]+")
DENIED_PARTS = {".claude", ".cred", ".keys", ".ssh", ".aws", ".gnupg", ".git",
                "secrets", ".secrets", "__pycache__"}
LABEL = "[SHIELD]"
LEGACY_KEY_RULES = ("api_key", "github", "slack", "aws", "google", "telegram", "private_key")
EXTRA_KEYS = (
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("telegram", re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}")),
)


def denied(path: Path, extra: tuple[Path, ...] = ()) -> bool:
    """Check all ancestors, including when a source directly names a forbidden subtree."""
    path = path.absolute()
    for part in path.parts:
        name = part.casefold()
        if (name in DENIED_PARTS or legacy.SECRET_FILE.search(part)
                or name.endswith((".env", ".keys", ".cred", ".p12", ".pfx", ".key"))
                or name in {".netrc", ".npmrc", ".pypirc"}):
            return True
    if any("client" in p.casefold() or "customer" in p.casefold() for p in path.parts[:-1]):
        return True
    return any(path.is_relative_to(root) for root in extra)


def layer_a(text: str, counts: Counter[str]) -> str:
    text, n = PEM.subn("[REDACTED]", text)
    counts["private_key"] += n
    for rule, pattern in (*EXTRA_KEYS, *zip(LEGACY_KEY_RULES, legacy.SECRET_VALUE, strict=True)):
        text, n = pattern.subn("[REDACTED]", text)
        counts[rule] += n
    text, n = legacy.ASSIGNED_SECRET.subn(r"\1[REDACTED]\2", text)
    counts["assignment"] += n
    text, n = legacy.EMAIL.subn("[EMAIL]", text)
    counts["email"] += n
    # Handle parentheses and dot-separated numbers before the legacy phone rule
    # can consume just the international prefix of a formatted number.
    def phone(match: re.Match[str]) -> str:
        value = match[0]
        if 10 <= sum(c.isdigit() for c in value) <= 15:
            counts["phone"] += 1
            return "[PHONE]"
        return value

    text = PHONE.sub(phone, text)
    text, n = legacy.PHONE.subn("[PHONE]", text)
    counts["phone"] += n
    return text


@dataclass(frozen=True)
class Hit:
    line: int
    rule: str
    value: str


class ScanError(ValueError):
    """The scanner could not attest to this text."""


class FailClosed(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        # scan_file logs and returns an empty generator on some I/O/plugin errors.
        raise ScanError("detect-secrets could not scan the temporary file")


def scan(path: Path) -> list[Hit]:
    # detect-secrets opens text in the process locale and silently skips files
    # it cannot decode. Never attest to a non-ASCII pack under such a locale.
    with path.open() as stream:
        if codecs.lookup(stream.encoding).name != "utf-8" and not path.read_bytes().isascii():
            raise ScanError("Run Python with -X utf8 for UTF-8 scanning")
    with default_settings() as settings:
        # A comment or a getter on an untrusted line must not exempt another
        # value on that line. The getter heuristic also backtracks on long prose.
        settings.disable_filters("detect_secrets.filters.allowlist.is_line_allowlisted",
                                 "detect_secrets.filters.heuristic.is_indirect_reference")
        logger = logging.getLogger("detect-secrets")
        previous_level = logger.level
        handler = FailClosed(logging.WARNING)
        logger.addHandler(handler)
        logger.setLevel(logging.WARNING)
        try:
            hits = [Hit(s.line_number, s.type, s.secret_value or "") for s in scan_file(str(path))]
        finally:
            logger.removeHandler(handler)
            logger.setLevel(previous_level)

    # The stock entropy plugins only test quoted literals in .txt. Also cover
    # bare base64, base64url and hex in prose/logs using the same two thresholds.
    base64, hex_string = Base64HighEntropyString(), HexHighEntropyString()
    with path.open(encoding="utf-8") as file:
        for i, line in enumerate(file, 1):
            for m in BARE.finditer(line):
                raw = m[0]
                plugin = hex_string if HEX.fullmatch(raw) else base64
                value = raw.lower() if plugin is hex_string else raw.replace("-", "+").replace("_", "/")
                if plugin.calculate_shannon_entropy(value) > plugin.entropy_limit:
                    hits.append(Hit(i, "bare " + plugin.secret_type, raw))
    return hits


def mask_hits(text: str, hits: list[Hit]) -> str:
    lines = text.split("\n")
    per_line: dict[int, set[str]] = defaultdict(set)
    for hit in hits:
        if not 1 <= hit.line <= len(lines):
            raise ScanError("Cannot map a finding to a corpus line")
        per_line[hit.line - 1].add(hit.value)
    for number, values in per_line.items():
        line = lines[number]
        spans = []
        for value in values:
            if not value or value not in line:
                spans = [(0, len(line))]
                break
            spans.extend(m.span() for m in re.finditer(re.escape(value), line))
        masked = []
        end = 0
        for start, stop in sorted(spans):
            if start >= end:
                masked.extend((line[end:start], LABEL))
            end = max(stop, end)
        lines[number] = "".join(masked) + line[end:]
    return "\n".join(lines)


def inspect_text(text: str, directory: Path) -> tuple[str, dict]:
    with TemporaryDirectory(dir=directory, prefix=".shield-") as tmp:
        path = Path(tmp) / "pack.txt"
        path.write_bytes(text.encode("utf-8"))
        hits = scan(path)
        if hits:
            text = mask_hits(text, hits)
            path.write_bytes(text.encode("utf-8"))
        remaining = scan(path)
    return text, {"initial": len(hits), "counts": dict(Counter(h.rule for h in hits)),
                  "rescan": len(remaining)}
