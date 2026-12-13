#!/usr/bin/env python3
"""Check literal quotes in the cited steps and recount frequencies by id."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

from corpus import PACK, ROOT, RUN, parse_pack, pretty, publish, read_pack, tokens


def ratio(part: int, total: int) -> str:
    return f"{part}/{total} ({part / total:.1%})" if total else "0/0 (no data)"


def cell(value: str) -> str:
    value = html.escape(value, quote=False)
    for char in ("\\", "|", "*", "_", "`", "[", "]"):
        value = value.replace(char, "\\" + char)
    return value.replace("\r", "").replace("\n", "<br>")


def check_finding(finding: dict, outcomes: dict[str, bool], steps: dict[str, str]) -> dict:
    for key in ("name", "stage", "mechanism", "outcome_difference", "agent_fix"):
        if not isinstance(finding[key], str) or not finding[key].strip():
            raise ValueError(f"Empty or invalid field {key}")
    ids, evidence = finding["affected_ids"], finding["evidence"]
    if not isinstance(ids, list) or not all(isinstance(tid, str) for tid in ids):
        raise ValueError("affected_ids must be a list of strings")
    if type(finding["count"]) is not int or not isinstance(evidence, list):
        raise ValueError("Invalid count or evidence format")
    unique = set(ids)
    known = unique.intersection(outcomes)
    warnings: list[str] = []
    if unique - known:
        warnings.append("Unknown affected_ids: " + ", ".join(sorted(unique - known)))
    if len(unique) != len(ids) or finding["count"] != len(known):
        warnings.append("The model's count or its list has duplicates and disagrees with the number of unique corpus records.")
    checked: list[dict] = []
    cited: set[str] = set()
    for item in evidence:
        ref, quote = item["ref"], item["quote"]
        if not isinstance(ref, str) or not isinstance(quote, str):
            raise ValueError("ref and quote must be strings")
        status = "not_found"
        if ref in steps and quote.strip() and quote in steps[ref]:
            status = "verified"
            tid = ref[1:].split(".", 1)[0]
            if tid in known:
                cited.add(tid)
            else:
                warnings.append(f"{ref} is missing from affected_ids.")
        checked.append({"ref": ref, "quote": quote, "status": status})
    if len(cited) < 3:
        warnings.append("Fewer than three affected runs have a verified quote.")
    solved = sum(outcomes[tid] for tid in known)
    return {**finding, "evidence": checked, "known_count": len(known), "resolved": solved,
            "unresolved": len(known) - solved, "verified": sum(c["status"] == "verified" for c in checked),
            "warnings": warnings}


def verify(answer: str, pack: str) -> dict:
    outcomes, steps = parse_pack(pack)
    obj = json.loads(answer)
    if not isinstance(obj, dict) or type(obj.get("total_records")) is not int:
        raise ValueError("Expected a JSON object with an integer total_records")
    if not isinstance(obj.get("findings"), list) or not obj["findings"]:
        raise ValueError("Expected a non-empty findings array")
    findings = [check_finding(f, outcomes, steps) for f in obj["findings"]]
    verified = sum(f["verified"] for f in findings)
    total = sum(len(f["evidence"]) for f in findings)
    warnings: list[str] = []
    if obj["total_records"] != len(outcomes):
        warnings.append(f"The model reported N={obj['total_records']}, the corpus has {len(outcomes)}.")
    if not 8 <= len(findings) <= 15:
        warnings.append(f"Got {len(findings)} types, the task requires 8-15.")
    return {"records": len(outcomes), "resolved": sum(outcomes.values()),
            "unresolved": len(outcomes) - sum(outcomes.values()), "steps": len(steps),
            "estimated_pack_tokens": tokens(len(pack)), "quotes": total, "verified": verified,
            "not_found": total - verified, "verified_fraction": verified / total if total else None,
            "warnings": warnings, "findings": findings}


def report(result: dict) -> str:
    n, solved, failed = result["records"], result["resolved"], result["unresolved"]
    out = ["# Agent failure map", "",
           f"**Verified quotes {ratio(result['verified'], result['quotes'])}.** "
           f"Not found {result['not_found']}.",
           f"The corpus has {n} runs, {solved} resolved and {failed} unresolved, "
           f"{result['steps']} steps and about {result['estimated_pack_tokens']} tokens.", "",
           "Frequencies are computed from the unique ids the model listed that exist in the corpus. "
           "Status verified means a literal match of the quote in the cited step. "
           "Semantic classification and completeness of the list are left to the reader.", "",
           "| Type | Affected | Resolved | Unresolved | Quotes verified |",
           "|---|---:|---:|---:|---:|"]
    for f in result["findings"]:
        out.append(f"| {cell(f['name'])} | {ratio(f['known_count'], n)} | {ratio(f['resolved'], solved)} "
                   f"| {ratio(f['unresolved'], failed)} | {ratio(f['verified'], len(f['evidence']))} |")
    for warning in result["warnings"]:
        out.extend(["", cell(warning)])
    for f in result["findings"]:
        out.extend(["", f"## {cell(f['name'])}", "", f"**Stage.** {cell(f['stage'])}",
                    "", f"**Mechanism.** {cell(f['mechanism'])}", "",
                    f"**Outcome difference (model).** {cell(f['outcome_difference'])}", "",
                    f"**Agent fix.** {cell(f['agent_fix'])}", "",
                    "| Step | Quote | Status |", "|---|---|---|"])
        for item in f["evidence"]:
            out.append(f"| {cell(item['ref'])} | {cell(item['quote'])} | {item['status']} |")
        for warning in f["warnings"]:
            out.extend(["", cell(warning)])
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=PACK)
    parser.add_argument("--answer", type=Path, default=RUN / "answer.md")
    parser.add_argument("--out-dir", type=Path, default=RUN)
    args = parser.parse_args()
    try:
        pack, answer = read_pack(args.pack), read_pack(args.answer)
        receipt_path = args.answer.with_name("usage.json")
        if args.answer.name == "answer.md" and receipt_path.is_file():
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            for key, text in (("pack_sha256", pack), ("answer_sha256", answer)):
                if receipt[key] != hashlib.sha256(text.encode("utf-8")).hexdigest():
                    raise ValueError(f"{key} does not match usage.json of this request")
        result = verify(answer, pack)
        publish(args.out_dir, {"verified.json": pretty(result), "report.md": report(result)})
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"verify: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {ratio(result['verified'], result['quotes'])}, not_found={result['not_found']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
