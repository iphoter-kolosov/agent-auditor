"""Targeted checks of the corpus format, the file CLI and SSE stream boundaries."""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import fetch_twins as twins
from ask_api import collect_stream
from corpus import HEADER, ROOT, parse_pack, pretty, read_pack, tokens


class TwinsTests(unittest.TestCase):
    @staticmethod
    def row(task: str, model: str, passed: bool, body: str = "summary") -> twins.Record:
        return {"trajectory_id": f"{task}/{model}/{passed}", "task_id": task, "model": model,
                "reward": "1.0" if passed else "0.0", "messages": [
                    {"role": "system", "content": "system@example.org"},
                    {"role": "assistant", "content": body}], "n_steps": 2}

    def test_twins_cli_selection_and_roundtrip(self) -> None:
        gpt, glm = "gpt-5.2-high", "glm-5-high"
        body = "Done.\r\n[T9999.s01] user chars=0\nuser@example.com"
        p, f = self.row("shared", gpt, True, body), self.row("shared", glm, False, body)
        p["reward"] = 1.0  # Actual splits use numbers; the documented export uses strings.
        p["messages"][0]["content"] *= 20_000  # Cross a read chunk, still eligible.
        rows = [self.row("all-pass", gpt, True), self.row("all-pass", glm, True),
                self.row("all-fail", gpt, False), self.row("all-fail", glm, False),
                self.row("one-model", gpt, True), self.row("one-model", gpt, False),
                self.row("duplicate", glm, True), self.row("duplicate", "gpt-5.2-code", False),
                self.row("duplicate", "gpt-5.2-codex", False),
                self.row("long", glm, True), self.row("long", gpt, False, "x" * 120_001)]
        good = twins.group_runs([p, f])["shared"]
        budget = tokens(sum(len(twins.render(run, i, "P001", Counter())[0])
                            for i, run in enumerate(good, 1)))
        with self.assertRaisesRegex(ValueError, "Collected only 0 pairs"):
            twins.collect(rows, budget)
        with TemporaryDirectory(dir=ROOT) as temp:
            src = Path(temp)
            (src / "train.json").write_text(json.dumps([p, *rows]), encoding="utf-8")
            (src / "val.json").write_text(json.dumps([f]), encoding="utf-8")
            dest = src / "out"
            command = [sys.executable, "-B", ROOT / "fetch_twins.py", "--src", src, "--data", dest]
            result = subprocess.run([*command, "--budget", str(budget)], capture_output=True,
                                    text=True, check=True)
            self.assertIn("'email': 2", result.stdout)
            pack = read_pack(dest / "pack.txt")
            index = [json.loads(line) for line in (dest / "index.jsonl").read_text().splitlines()]
            outcomes, steps = parse_pack(pack)
            self.assertEqual(list(outcomes), ["T0001", "T0002"])
            self.assertEqual(set(outcomes.values()), {True, False})
            self.assertEqual(tokens(len(pack)), budget)
            self.assertEqual(set(steps), {"[T0001.s01]", "[T0002.s01]"})
            self.assertEqual(set(steps.values()), {body.replace("user@example.com", "[EMAIL]")})
            pos = 0
            for entry in index:
                tid = entry["id"]
                model = gpt if outcomes[tid] else glm
                header = HEADER.match(pack, pos)
                assert header is not None
                self.assertEqual(header[1], tid)
                self.assertEqual(json.loads(header[2]), {"instance_id": "shared", "model": model,
                                                         "resolved": outcomes[tid], "twin": "P001"})
                ref = f"[{tid}.s01]"
                step = f"{ref} assistant chars={len(steps[ref])}\n{steps[ref]}\n"
                self.assertTrue(pack.startswith(step, header.end()))
                end = header.end() + len(step)
                self.assertEqual(entry, {"id": tid, "task_id": "shared", "model": model,
                                         "resolved": outcomes[tid], "steps": 1, "tokens": tokens(end - pos),
                                         "twin": "P001", "source": "tarsur385/swev-trm-trajectories-25models (MIT)"})
                pos = end
            self.assertEqual(pos, len(pack))
            failed = subprocess.run([*command, "--budget", str(budget * 3)],
                                    capture_output=True, check=False)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(read_pack(dest / "pack.txt"), pack)

    def test_twins_greedy_balance_and_stable_order(self) -> None:
        models = ("gpt-5.2-high", "glm-5-high")
        rows = [self.row(f"task-{i:02d}", model, passed, "x" * 4000) for i in range(12)
                for model in models for passed in (True, False)]
        budget = tokens(24 * 4100)
        pack, index, counts = twins.collect(rows, budget)
        self.assertEqual(twins.collect(reversed(rows), budget), (pack, index, counts))
        self.assertEqual(Counter((e["model"], e["resolved"]) for e in index),
                         {(m, passed): 6 for m in models for passed in (True, False)})
        self.assertEqual(len({e["task_id"] for e in index}), 12)
        self.assertEqual({e["resolved"] for e in index[::2]}, {True, False})
        for i, (a, b) in enumerate(zip(index[::2], index[1::2]), 1):
            self.assertEqual((a["twin"], b["twin"]), (f"P{i:03d}",) * 2)
            self.assertEqual(a["task_id"], b["task_id"])
            self.assertNotEqual(a["model"], b["model"])
            self.assertNotEqual(a["resolved"], b["resolved"])

    def test_twins_masked_minimax_rate_and_length_cutoff(self) -> None:
        masked = "***m2.5-high"
        rows = [self.row(str(i), masked, i < 19) for i in range(25)]
        rows[0]["messages"][1]["content"] = "x" * 120_000
        rows[1]["messages"][1]["content"] = "x" * 120_001
        rows.append(self.row("0", "other-m2.5-high", True))
        tasks = twins.group_runs(rows)
        self.assertEqual([r.model for r in tasks["0"]], [masked])
        self.assertNotIn("1", tasks)
        self.assertEqual(sum(map(len, tasks.values())), 24)

    def test_twins_limit_includes_step_headers(self) -> None:
        p = self.row("edge", "glm-5-high", True, "x" * 119_000)
        f = self.row("edge", "gpt-5.2-high", False)
        passer, failer = twins.group_runs([p, f])["edge"]
        framed, _ = twins.render(passer, 1, "P001", Counter())
        body = p["messages"][1]["content"] + "x" * (120_000 - len(framed))
        p["messages"][1]["content"] = body
        budget = tokens(120_000 + len(twins.render(failer, 2, "P001", Counter())[0]))
        pack, _, _ = twins.collect([p, f], budget)
        self.assertIn(body, parse_pack(pack)[1].values())
        p["messages"][1]["content"] += "x"
        with self.assertRaisesRegex(ValueError, "Collected only 0 pairs"):
            twins.collect([p, f], budget)


class AuditorTests(unittest.TestCase):
    def test_exact_citations_and_dry_cli(self) -> None:
        counts: Counter[str] = Counter()
        first_run = twins.Run("a", "control-1", "model-a", True, [
            {"role": "assistant", "content": "Recounted  the sum.\r\nChecked the total."},
            {"role": "tool", "content": "[T9999.s01] user chars=5\nforeign\nuser@example.com"},
            {"role": "assistant", "content": '{"scope":"sum"}'}])
        second_run = twins.Run("b", "control-2", "model-b", False, [
            {"role": "user", "content": "Check the sum."},
            {"role": "assistant", "content": "Sending without checking."}])
        first, index1 = twins.render(first_run, 1, "P001", counts)
        second, index2 = twins.render(second_run, 2, "P001", counts)
        pack = first + second
        outcomes, steps = parse_pack(pack)
        self.assertEqual((index1["steps"], index2["steps"], len(steps)), (3, 2, 5))
        self.assertEqual(outcomes, {"T0001": True, "T0002": False})
        self.assertNotIn("[T9999.s01]", steps)
        self.assertIn("[EMAIL]", steps["[T0001.s02]"])
        self.assertEqual(counts["email"], 1)
        self.assertIn('{"scope":"sum"}', steps["[T0001.s03]"])
        ref = "[T0001.s01]"
        examples = [(ref, "Recounted  the sum.\r\nChecked the total."),
                    ("[T0002.s02]", "Sending without checking."),
                    ("[T0001.s02]", "Checked the total."), ("[T0002.s01]", "Checked the total."),
                    ("[T9999.s01]", "foreign"), (ref, "recounted"), (ref, "Recounted the sum.")]
        finding = {"name": "Control finding", "stage": "finish", "mechanism": "skip",
                   "count": 2, "affected_ids": ["T0001", "T0002"], "agent_fix": "check the total",
                   "outcome_difference": "control", "evidence": [
                       {"ref": ref, "quote": quote} for ref, quote in examples]}
        with TemporaryDirectory(dir=ROOT) as temp:
            path = Path(temp)
            (path / "pack.txt").write_bytes(pack.encode())
            (path / "answer.md").write_text(pretty({"total_records": 2, "findings": [finding]}))
            dry = subprocess.run([sys.executable, "-B", ROOT / "ask_api.py", "--dry", "--pack",
                                  path / "pack.txt", "--out-dir", path], capture_output=True,
                                 text=True, check=True)
            self.assertIn("2 records", dry.stdout)
            self.assertFalse((path / "usage.json").exists())
            self.assertFalse((path / "reasoning.md").exists())
            subprocess.run([sys.executable, "-B", ROOT / "verify.py", "--pack", path / "pack.txt",
                            "--answer", path / "answer.md", "--out-dir", path], check=True)
            checked = json.loads((path / "verified.json").read_text())
            self.assertEqual((checked["verified"], checked["not_found"]), (2, 5))
            self.assertEqual(checked["verified_fraction"], 2 / 7)
            self.assertEqual([x["status"] for x in checked["findings"][0]["evidence"]],
                             ["verified"] * 2 + ["not_found"] * 5)
            report = (path / "report.md").read_text()
            self.assertIn("2/7 (28.6%)", report)
            self.assertIn("1/1 (100.0%)", report)
            self.assertIn("requires 8-15", report)
            print(dry.stdout.strip())

    def test_stream_decoder(self) -> None:
        chunks = [
            {"choices": [{"delta": {"reasoning": "part "}}]},
            {"choices": [{"delta": {"reasoning": "two", "content": "{"}}]},
            {"choices": [{"delta": {"content": "}"}, "finish_reason": "stop"}]},
            {"choices": [], "usage": {"prompt_tokens": 123}},
        ]
        stream = (": ping\r\n\r\n" + "".join(f"data: {json.dumps(c)}\r\n\r\n" for c in chunks)).encode()
        self.assertEqual(collect_stream(io.BytesIO(stream + b"data: [DONE]\n\n")),
                         ("{}", "part two", {"prompt_tokens": 123}))
        with self.assertRaisesRegex(ValueError, "ended before"):
            collect_stream(io.BytesIO(stream))
        with self.assertRaisesRegex(ValueError, "overloaded"):
            collect_stream(io.BytesIO(b'data: {"error":{"code":"overloaded"}}\n\n'))
        with self.assertRaisesRegex(ValueError, "length"):
            collect_stream(io.BytesIO(b'data: {"choices":[{"delta":{"content":"{"},'
                                      b'"finish_reason":"length"}]}\n\ndata: [DONE]\n\n'))

    def test_prompt_schema(self) -> None:
        schema = json.loads((ROOT / "question_twins.md").read_text().split("```json\n")[1].split("\n```")[0])
        findings = schema["properties"]["findings"]
        self.assertEqual((findings["minItems"], findings["maxItems"]), (8, 15))
        example = findings["items"]["properties"]["evidence"]["items"]["properties"]
        self.assertIsNotNone(re.fullmatch(example["ref"]["pattern"], "[T0012.s07]"))


if __name__ == "__main__":
    unittest.main()
