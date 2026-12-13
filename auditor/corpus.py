"""On-disk format shared by the collector and the literal citation checker."""
from __future__ import annotations

import fcntl
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
RUN = ROOT.parent / "runs" / "live"
PACK = ROOT.parent / "data" / "pack.txt"
HEADER = re.compile(r"=== (T[0-9]{4,}) (\{[^\n]*\}) ===\n")
STEP = re.compile(r"(\[(T[0-9]{4,})\.s([0-9]{2,})\]) ([\w-]+) chars=([0-9]+)\n")


def tokens(chars: int) -> int:
    return round(chars / 3.5)


def compact(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def pretty(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def publish(directory: Path, files: dict[str, str]) -> None:
    """Stage complete UTF-8 files on the same filesystem before replacing outputs."""
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory, prefix=".audit-") as tmp:
        for name, body in files.items():
            (Path(tmp) / name).write_bytes(body.encode("utf-8"))
        fd = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            for name in files:
                (Path(tmp) / name).replace(directory / name)
        finally:
            os.close(fd)


def read_pack(path: Path) -> str:
    # Keep CRLF inside a logged command/output intact for literal matching.
    return path.read_bytes().decode("utf-8")


def parse_pack(text: str) -> tuple[dict[str, bool], dict[str, str]]:
    outcomes: dict[str, bool] = {}
    steps: dict[str, str] = {}
    pos = 0
    while pos < len(text):
        header = HEADER.match(text, pos)
        if not header:
            raise ValueError(f"Corrupted record header at position {pos}")
        tid, metadata = header.groups()
        resolved = json.loads(metadata)["resolved"]
        if tid in outcomes or type(resolved) is not bool:
            raise ValueError(f"Duplicate id or invalid outcome label in {tid}")
        outcomes[tid] = resolved
        pos = header.end()
        number = 0
        while step := STEP.match(text, pos):
            number += 1
            ref, owner, seq, _, length = step.groups()
            if owner != tid or seq != f"{number:02d}":
                raise ValueError(f"Wrong step sequence at {ref}")
            end = step.end() + int(length)
            if text[end:end + 1] != "\n":
                raise ValueError(f"Truncated step body {ref}")
            steps[ref] = text[step.end():end]
            pos = end + 1
        if not number:
            raise ValueError(f"{tid} has no steps")
    if not outcomes:
        raise ValueError("Empty corpus")
    return outcomes, steps
