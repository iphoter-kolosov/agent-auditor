"""Deterministic reading of local sources and a boundary index in the sanitized corpus."""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from lab_shield import denied, layer_a


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def absolute(path: Path) -> Path:
    return Path(os.path.abspath(path.expanduser()))


def linked(path: Path) -> bool:
    return path.is_symlink() or any(parent.is_symlink() for parent in path.parents)


def blocked_dir(path: Path, deny: tuple[Path, ...]) -> bool:
    return denied(path / "_", deny)


def raise_walk_error(error: OSError) -> None:
    raise error


def walk(root: Path, deny: tuple[Path, ...], counts: Counter[str]) -> Iterator[Path]:
    for base, dirs, files in os.walk(root, onerror=raise_walk_error):
        parent = Path(base)
        allowed = []
        for name in sorted(dirs):
            path = parent / name
            if blocked_dir(path, deny) or path.is_symlink():
                counts["skipped_dir"] += 1
            else:
                allowed.append(name)
        dirs[:] = allowed
        for name in sorted(files):
            yield parent / name


@dataclass
class Draft:
    counts: Counter[str] = field(default_factory=Counter)
    sources: list[str] = field(default_factory=list)
    chunks: list[str] = field(default_factory=list)
    headers: list[int] = field(default_factory=list)
    steps: dict[str, tuple[int, int]] = field(default_factory=dict)
    lines: int = 0
    records: int = 0

    def append(self, value: str) -> None:
        if not value.endswith("\n"):
            value += "\n"
        self.chunks.append(value)
        self.lines += value.count("\n")

    def body(self, text: str) -> None:
        self.append(layer_a(text.replace("\r\n", "\n").replace("\r", "\n"), self.counts))

    def jsonl(self, path: Path) -> None:
        with path.open(encoding="utf-8") as file:
            for n, line in enumerate(file, 1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    raise ValueError(f"Invalid JSONL at line {n}") from None
                self.records += 1
                tid = f"T{self.records:04d}"
                # Retain row metadata as well as every message/step in source order.
                key = next((k for k in ("steps", "messages") if isinstance(record, dict)
                            and isinstance(record.get(k), list)), None)
                if key:
                    steps = record.pop(key)
                    self.append(f"[{tid}] {key}")
                    self.body(json.dumps(record, ensure_ascii=False))
                else:
                    steps = [record]
                for i, step in enumerate(steps, 1):
                    ref = f"{tid}.s{i:02d}"
                    self.append(f"[{ref}]")
                    start = self.lines
                    self.body(step if isinstance(step, str) else json.dumps(step, ensure_ascii=False))
                    self.steps[ref] = (start, self.lines)

    def index(self, text: str) -> tuple[list[dict], dict[str, tuple[int, int]]]:
        # Only offsets recorded by the packer establish boundaries. Text that looks
        # like another file/step header inside a source is ordinary quoted evidence.
        starts = [0, *(m.end() for m in re.finditer("\n", text))]
        if len(starts) != self.lines + 1:
            raise ValueError("SHIELD changed the number of corpus lines")
        files = []
        names = set()
        for header, following in zip(self.headers, [*self.headers[1:], self.lines]):
            body, end = starts[header + 1], starts[following]
            match = re.fullmatch(r"=== FILE (.+) ===\n", text[starts[header]:body])
            if not match or match[1] in names:
                raise ValueError("Invalid or duplicate file name after SHIELD")
            names.add(match[1])
            files.append({"path": match[1], "start": body, "end": end,
                          "sha256": digest(text[body:end])})
        return files, {ref: (starts[a], starts[b]) for ref, (a, b) in self.steps.items()}


def read_text(path: Path) -> str | None:
    with path.open("rb") as file:
        prefix = file.read(8192)
        if b"\x00" in prefix:
            return None
        data = prefix + file.read()
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def collect(specs: list[str], excludes: list[Path], runs: Path) -> Draft:
    draft = Draft()
    seen: set[Path] = set()
    jsonl_inputs = {absolute(Path(s.removeprefix("jsonl:"))) for s in specs if s.startswith("jsonl:")}
    for i, spec in enumerate(specs, 1):
        if not spec.isprintable():
            raise ValueError("Invalid character in the source description")
        kind, _, location = spec.partition(":")
        if kind not in {"dir", "git", "jsonl"} or not location:
            raise ValueError("A source must have a dir:, git: or jsonl: prefix")
        includes: list[str] = []
        if kind == "git":
            location, sep, selection = location.partition(":")
            if sep:
                includes = selection.split(",")
                if any(not p or Path(p).is_absolute() or ".." in Path(p).parts for p in includes):
                    raise ValueError("Relative git subdirectories expected")
            if not location:
                raise ValueError("No local git repository given")
        root = absolute(Path(location))
        base = root.parent if kind == "jsonl" else root
        deny = (runs, *(absolute(p) for p in excludes), *(absolute(base / p) for p in excludes))
        if (linked(root) or denied(root, deny)
                or (kind != "jsonl" and blocked_dir(root, deny))):
            raise ValueError("The source path is denied by SHIELD")
        if kind != "jsonl" and not root.is_dir():
            raise ValueError("Source directory not found")
        draft.sources.append(layer_a(spec, draft.counts))
        if kind == "git":
            result = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "ls-files",
                                     "-z", "--", *includes], capture_output=True, check=True)
            paths = (root / os.fsdecode(s) for s in result.stdout.split(b"\0") if s)
        elif kind == "dir":
            paths = walk(root, deny, draft.counts)
        else:
            if not root.is_file():
                raise ValueError("JSONL file not found")
            paths = iter([root])
        for path in paths:
            if denied(path, deny) or linked(path):
                draft.counts["skipped_path"] += 1
                continue
            if path in seen or (kind != "jsonl" and path in jsonl_inputs):
                continue
            if not path.exists() or not stat.S_ISREG(path.stat().st_mode):
                draft.counts["skipped_non_file"] += 1
                continue
            body = None if kind == "jsonl" else read_text(path)
            if kind != "jsonl" and body is None:
                draft.counts["skipped_binary"] += 1
                continue
            name = path.relative_to(base).as_posix()
            if any(not char.isprintable() for char in name):
                raise ValueError("Invalid character in the file name")
            if len(specs) > 1:
                name = f"src{i}/{name}"
            seen.add(path)
            draft.headers.append(draft.lines)
            draft.append(f"=== FILE {layer_a(name, draft.counts)} ===")
            if body is None:
                draft.jsonl(path)
            else:
                draft.body(body)
    if not draft.headers:
        raise ValueError("No UTF-8 files left after selection")
    return draft
