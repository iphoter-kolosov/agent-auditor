"""Literal verification of quotes within the bounds of the cited file or step."""
from __future__ import annotations

import re
from bisect import bisect_right

from lab_pack import digest

# Square brackets within a path are common in route names and redaction labels.
PATH = r"(?:[^\n\[\]]|\[[^\n\[\]]*\])+?:\d+"
REF = rf"\[(?:T\d{{4,}}\.s\d{{2,}}|{PATH})\]"
QUOTE = r'(?:«[^«»]*»|“[^“”]*”|"[^"]*"|`[^`]*`)'
GAP = r"[ \t]*(?:\r?\n[ \t]*)?"
PAIR = re.compile(rf"(?P<before>{QUOTE}){GAP}(?P<right>{REF})"
                  rf"|(?P<left>{REF}){GAP}(?P<after>{QUOTE})|(?P<alone>{REF})")
BULLET = re.compile(r"^[ \t]*(?:[-*+] |\d+[.)] )", re.MULTILINE)


def verify(pack: str, manifest: dict, answer: str) -> dict:
    files = {f["path"]: (f["start"], f["end"]) for f in manifest["files"]}
    steps = manifest["steps"]
    evidence = []
    bullets = [m.start() for m in BULLET.finditer(answer)]
    line_breaks = [] if bullets else [m.start() for m in re.finditer("\n", answer)]
    cited_lines: dict[int, int] = {}
    for match in PAIR.finditer(answer):
        if bullets:
            finding = bisect_right(bullets, match.start())
        else:
            line = bisect_right(line_breaks, match.start())
            finding = cited_lines.setdefault(line, len(cited_lines) + 1)
        ref = match["right"] or match["left"] or match["alone"]
        quote = (match["before"] or match["after"] or "")[1:-1]
        key = ref[1:-1]
        if ":" in key:
            path, number = key.rsplit(":", 1)
            bounds = files.get(path) if number.strip("0") else None
        else:
            bounds = steps.get(key)
        ok = bool(bounds and quote.strip() and pack.find(quote, *bounds) >= 0)
        evidence.append({"finding": finding, "ref": ref, "quote": quote,
                         "status": "verified" if ok else "not_found"})
    confirmed = sum(e["status"] == "verified" for e in evidence)
    return {"pack_sha256": manifest["pack_sha256"], "answer_sha256": digest(answer),
            "findings": len(bullets) or len(cited_lines), "quotes": len(evidence), "verified": confirmed,
            "verified_fraction": confirmed / len(evidence) if evidence else None,
            "evidence": evidence}


def share(report: dict) -> str:
    fraction = report["verified_fraction"]
    if fraction is None:
        return "0/0 (no quotes)"
    return f"{report['verified']}/{report['quotes']} ({fraction:.1%})"
