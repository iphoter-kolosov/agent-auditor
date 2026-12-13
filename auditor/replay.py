#!/usr/bin/env python3
"""Offline replay of a recorded run: re-check every quote against the cited step text.

No API key and no network. The recorded answer (verified.json) was produced by Savant;
the cited step bodies (cited_steps.json) were cut from the exact corpus the model read
(sha256 in usage.json). This script recomputes each verdict independently and prints it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def replay(run_dir: Path, forge: bool) -> int:
    verified = json.loads((run_dir / "verified.json").read_text(encoding="utf-8"))
    steps = json.loads((run_dir / "cited_steps.json").read_text(encoding="utf-8"))
    usage = json.loads((run_dir / "usage.json").read_text(encoding="utf-8"))
    print(f"run {run_dir.name}: model={usage['model']} records={usage['records']} "
          f"prompt_tokens={usage['usage']['prompt_tokens']:,} corpus_sha256={usage['pack_sha256'][:16]}...")
    names_file = run_dir / "names_en.json"
    names = json.loads(names_file.read_text(encoding="utf-8")) if names_file.is_file() else []
    total = ok = mismatches = 0
    for number, finding in enumerate(verified["findings"], 1):
        hits = 0
        for item in finding["evidence"]:
            quote = item["quote"] + ("<<forged>>" if forge and total == 0 else "")
            found = bool(quote.strip()) and quote in steps.get(item["ref"], "")
            total += 1
            ok += found
            hits += found
            if found != (item["status"] == "verified") and not forge:
                mismatches += 1
        print(f"  {number}. {finding['known_count']:>2} runs  quotes {hits}/{len(finding['evidence'])}  {names[number - 1] if number <= len(names) else finding['name']}")
    print(f"verified {ok}/{total} ({ok / total:.1%}); disagreements with the recorded verdicts: {mismatches}")
    return 1 if mismatches else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--forge", action="store_true",
                        help="corrupt the first quote to show that a forged quote is rejected")
    args = parser.parse_args()
    return replay(args.run_dir, args.forge)


if __name__ == "__main__":
    sys.exit(main())
