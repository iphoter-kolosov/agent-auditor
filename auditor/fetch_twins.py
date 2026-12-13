#!/usr/bin/env python3
"""Build same-task pairs of runs with different outcomes from train.json and val.json."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from corpus import ROOT, compact, publish, tokens

sys.path.insert(0, str(ROOT.parent / "shield"))
from pack import redact

BUDGET = 1_800_000
MAX_CHARS = 120_000
SEED = 42
SOURCE = "tarsur385/swev-trm-trajectories-25models (MIT)"
MINIMAX = "minimax-m2.5-high"
FRONTIER = {"claude-opus-4.6", "claude-4.5-opus-high", "gpt-5.2-high",
            "gemini-3-flash-high", "glm-5-high", MINIMAX}


class Message(TypedDict):
    role: str
    content: str


class Record(TypedDict):
    trajectory_id: str
    task_id: str
    model: str
    reward: float | str
    messages: list[Message]
    n_steps: int


@dataclass
class Run:
    trajectory_id: str
    task_id: str
    model: str
    resolved: bool
    messages: list[Message]


def read_records(path: Path) -> Iterator[Record]:
    """Decode a JSON array incrementally; a split can be hundreds of MB on one line."""
    decoder = json.JSONDecoder()
    chunk = 256 * 1024
    with path.open(encoding="utf-8") as stream:
        def following(rest: str) -> str:
            while not (rest := rest.lstrip(" \r\n\t")):
                rest = stream.read(chunk)
                if not rest:
                    break
            return rest

        buf = following("")
        if not buf.startswith("["):
            raise ValueError(f"{path}: expected a JSON array")
        buf = following(buf[1:])
        if not buf.startswith("]"):
            while True:
                if not buf.startswith("{"):
                    raise ValueError(f"{path}: expected a record")
                while True:
                    try:
                        row, end = decoder.raw_decode(buf)
                        break
                    except json.JSONDecodeError:
                        extra = stream.read(chunk)
                        if not extra:
                            raise
                        buf += extra
                yield row
                buf = following(buf[end:])
                if buf.startswith("]"):
                    break
                if not buf.startswith(","):
                    raise ValueError(f"{path}: expected a comma or the end of the array")
                buf = following(buf[1:])
        if following(buf[1:]):
            raise ValueError(f"{path}: data after the end of the array")


def group_runs(rows: Iterable[Record]) -> dict[str, list[Run]]:
    tasks: dict[str, list[Run]] = defaultdict(list)
    totals: Counter[str] = Counter()
    passed: Counter[str] = Counter()
    for row in rows:
        model = row["model"]
        if model not in FRONTIER and not model.endswith("m2.5-high"):
            continue
        reward = row["reward"]
        if reward not in ("0.0", "1.0", 0.0, 1.0) or isinstance(reward, bool):
            raise ValueError(f"Invalid reward in {row['trajectory_id']}")
        resolved = reward in ("1.0", 1.0)
        totals[model] += 1
        passed[model] += int(resolved)
        messages = [m for m in row["messages"] if m["role"] != "system"]
        if messages and sum(len(m["content"]) for m in messages) <= MAX_CHARS:
            tasks[row["task_id"]].append(Run(row["trajectory_id"], row["task_id"],
                                             model, resolved, messages))

    pool = FRONTIER
    if MINIMAX not in totals:
        aliases = {m for m in totals if m.endswith("m2.5-high")
                   and round(passed[m] / totals[m], 2) == 0.76}
        if len(aliases) > 1:
            raise ValueError("Several models match the MiniMax mask")
        pool = FRONTIER | aliases
    return {task: [run for run in runs if run.model in pool] for task, runs in tasks.items()}


def render(run: Run, number: int, twin: str, counts: Counter[str]) -> tuple[str, dict]:
    tid = f"T{number:04d}"
    task = redact(run.task_id, counts)
    meta = {"instance_id": task, "resolved": run.resolved, "model": run.model, "twin": twin}
    parts = [f"=== {tid} {compact(meta)} ===\n"]
    for seq, message in enumerate(run.messages, 1):
        role = message["role"]
        if not re.fullmatch(r"[\w-]+", role):
            raise ValueError(f"Invalid role in {run.trajectory_id}, step {seq}")
        body = redact(message["content"], counts)
        parts.append(f"[{tid}.s{seq:02d}] {role} chars={len(body)}\n{body}\n")
    text = "".join(parts)
    return text, {"id": tid, "task_id": task, "model": run.model, "resolved": run.resolved,
                  "steps": len(run.messages), "tokens": tokens(len(text)), "twin": twin,
                  "source": SOURCE}


def collect(rows: Iterable[Record], budget: int) -> tuple[str, list[dict], Counter[str]]:
    if budget <= 0:
        raise ValueError("--budget must be positive")
    tasks = group_runs(rows)
    rng = random.Random(SEED)
    passes: Counter[str] = Counter()
    fails: Counter[str] = Counter()
    counts: Counter[str] = Counter()
    parts: list[str] = []
    entries: list[dict] = []
    chars = 0
    for task in sorted(tasks, key=lambda t: hashlib.sha256(f"{SEED}:{t}".encode()).digest()):
        runs = sorted(tasks[task], key=lambda run: run.trajectory_id)
        pairs = [(p, f) for p in runs if p.resolved for f in runs
                 if not f.resolved and p.model != f.model]
        if not pairs:
            continue
        # A seeded tie break; minimizing the sum minimizes squared counts in both roles.
        rng.shuffle(pairs)
        pairs.sort(key=lambda pair: passes[pair[0].model] + fails[pair[1].model])
        twin = f"P{len(entries) // 2 + 1:03d}"
        reverse = rng.randrange(2)
        for passer, failer in pairs:
            pair_counts: Counter[str] = Counter()
            ordered = (failer, passer) if reverse else (passer, failer)
            rendered = [render(run, len(entries) + i, twin, pair_counts)
                        for i, run in enumerate(ordered, 1)]
            lengths = [len(text) for text, _ in rendered]
            if max(lengths) > MAX_CHARS:
                continue
            next_chars = chars + sum(lengths)
            if tokens(next_chars) > budget * 1.05:
                continue
            for text, entry in rendered:
                parts.append(text)
                entries.append(entry)
            chars = next_chars
            passes[passer.model] += 1
            fails[failer.model] += 1
            counts.update(pair_counts)
            break
        if tokens(chars) >= budget:
            break
    if not entries or tokens(chars) < budget * 0.95:
        raise ValueError(f"Collected only {len(entries) // 2} pairs and ~{tokens(chars)} tokens "
                         f"for a budget of {budget}")
    return "".join(parts), entries, counts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", type=Path, default=Path("data/hf-source"))
    parser.add_argument("--data", type=Path, default=ROOT.parent / "data")
    parser.add_argument("--budget", type=int, default=BUDGET)
    args = parser.parse_args()
    try:
        rows = (row for split in ("train.json", "val.json")
                for row in read_records(args.src.expanduser() / split))
        pack, entries, counts = collect(rows, args.budget)
        publish(args.data.expanduser(), {"pack.txt": pack, "index.jsonl": "".join(
            compact(entry) + "\n" for entry in entries)})
    except (OSError, ValueError, KeyError) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Pairs: {len(entries) // 2}, records: {len(entries)}, tokens: ~{tokens(len(pack))}")
    print(f"Redactions: {dict(counts)}")
    roles = Counter((e["model"], e["resolved"]) for e in entries)
    models = {e["model"] for e in entries} | (FRONTIER - {MINIMAX})
    if not any(model.endswith("m2.5-high") for model in models):
        models.add(MINIMAX)
    for model in sorted(models):
        print(f"{model}: pass={roles[model, True]} fail={roles[model, False]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
