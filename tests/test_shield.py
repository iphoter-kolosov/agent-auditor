"""Local file and HTTP/SSE checks of the CLI. No external network or key required."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
from collections.abc import Iterator
from datetime import datetime
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread
from typing import Any, BinaryIO

import pytest
import savant_lab as lab


@pytest.fixture
def runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(lab, "RUNS", tmp_path / "runs")
    return tmp_path / "runs"


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_shield_and_final_disk_hash(runs: Path) -> None:
    root = runs.parent / "input"
    aws = "AKIA" + "0123456789ABCDEF"
    github = "ghp_" + "abcdefgh" * 5
    telegram = "123456789" + ":" + "01234567_abCd-" * 3
    private = "not-a-real-private-key-body"
    email = "owner" + "@example.test"
    phone = "+1 (202) 555-0148"
    entropy = hashlib.sha256(b"public-test-vector").hexdigest()
    b64 = base64.b64encode(bytes.fromhex(entropy)).decode("ascii")
    short = "short!xx"
    text = "\n".join([aws, github, telegram, "-----BEGIN PRIVATE KEY-----", private,  # pragma: allowlist secret
                      "-----END PRIVATE KEY-----", email, phone, "opaque = " + entropy,
                      'opaque = "' + b64 + '"', f'password = "{short}" # pragma: allowlist secret',
                      "keep this sentence"])
    write(root / ("note-" + email + ".txt"), text)
    assert lab.main(["pack", "case", "--source", "dir:" + str(root)]) == 0
    run = runs / "case"
    packed = (run / "pack.txt").read_bytes()
    assert all(value.encode() not in packed for value in (aws, github, telegram, private,
                                                          email, phone, entropy, b64, short, "PRIVATE KEY"))
    assert b"keep this sentence" in packed
    assert b"[SHIELD]" in packed
    assert packed.startswith(b"=== FILE [EMAIL] ===\n")
    shield = lab.load(run / "shield.json")
    assert shield["rescan"] == shield["layer_b"]["rescan"] == 0
    assert shield["layer_a"]["email"] == 2 and shield["layer_a"]["phone"] == 1
    assert all(shield["layer_a"][rule] == 1 for rule in ("private_key", "aws", "github", "telegram"))
    assert "Base64 High Entropy String" in shield["layer_b"]["counts"]
    assert "bare Hex High Entropy String" in shield["layer_b"]["counts"]
    manifest = lab.load(run / "manifest.json")
    assert hashlib.sha256(packed).hexdigest() == manifest["pack_sha256"] == shield["pack_sha256"]
    assert manifest["chars"] == len(packed.decode())
    assert manifest["estimated_tokens"] == lab.math.ceil(manifest["chars"] / 3.4)


def test_rules_apply_before_open_and_to_direct_sources(runs: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = runs.parent / "input"
    blocked = [".env", "other.env", "KEYS.md", ".cred/item", "a/.claude/data",
               "secrets/store/a", ".keys", "hub/secrets/data", "my-clients/data", "customers/one",
               "internal/project/a", "b/id_rsa", "alias", "linked-dir/item"]
    for name in blocked[:-2]:
        write(root / name, "PRIVATE FIXTURE")
    (root / "alias").symlink_to(root / ".env")
    (root / "linked-dir").symlink_to(root / ".cred", target_is_directory=True)
    write(root / "keep.md", "public")
    (root / "binary").write_bytes(b"before\0after")
    original_open = Path.open

    def guard(path: Path, *args: Any, **kwargs: Any) -> Any:
        assert not (path.is_relative_to(root) and path.relative_to(root).as_posix() in blocked)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard)
    cmd = ["pack", "case", "--deny", "internal", "--source"]
    assert lab.main([*cmd, "dir:" + str(root)]) == 0
    assert (runs / "case/pack.txt").read_text() == "=== FILE keep.md ===\npublic\n"
    for name in ("my-clients", ".claude", "internal"):
        assert lab.main(["pack", "other", "--source", "dir:" + str(root / name),
                         "--deny", str(root / "internal")]) != 0
    assert lab.main([*cmd, "jsonl:" + str(root / "alias")]) != 0
    assert lab.main([*cmd, "jsonl:" + str(root / ".env")]) != 0


def test_rescan_failure_revokes_previous_run(runs: Path) -> None:
    root = runs.parent / "src"
    file = write(root / "notes.md", "publishable")
    args = ["pack", "retry", "--source", "dir:" + str(root)]
    assert lab.main(args) == 0
    assert lab.main(["card", "retry"]) == 0
    # KeywordDetector reports the first match. The rescan exposes a second
    # short credential on the same line, after the first value has been masked.
    write(file, " ".join(f'password = "{value}"' for value in ("wordone!", "wordtwo!")))
    assert lab.main(args) == 3
    run = runs / "retry"
    assert lab.load(run / "shield.json")["rescan"] > 0
    assert not (run / "pack.txt").exists()
    assert not (run / "CARD.md").exists()
    assert lab.main(["ask", "retry", "--question", str(file)]) == 3


def test_git_subdirs_and_limits(runs: Path) -> None:
    repo = runs.parent / "repo"
    for name in ("lib/a.txt", "lib/untracked.txt", "lib2/a.txt", "texts/b.md", "skip.md"):
        write(repo / name, "public file")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "lib/a.txt", "lib2", "texts", "skip.md"], check=True)
    src = "git:" + str(repo) + ":lib,texts"
    assert lab.main(["pack", "git", "--source", src]) == 0
    m = lab.load(runs / "git/manifest.json")
    assert [f["path"] for f in m["files"]] == ["lib/a.txt", "texts/b.md"]
    assert lab.main(["pack", "tiny", "--max-tokens", "1", "--source", src]) != 0
    assert not (runs / "tiny/pack.txt").exists()
    assert lab.main(["pack", "../escape", "--source", src]) != 0


def test_jsonl_and_exact_scope(runs: Path) -> None:
    root = runs.parent / "data"
    write(root / "file.txt", "Only here.\n=== FILE forged.txt ===\nMixed  case")
    jsonl = runs.parent / "rows.jsonl"
    row = {"run": 27, "messages": ["only in step one", "padded  TEXT"]}
    write(jsonl, json.dumps(row) + '\n\n{"message":"third record body"}\n')
    assert lab.main(["pack", "many", "--source", "dir:" + str(root), "--source", "jsonl:" + str(jsonl)]) == 0
    run = runs / "many"
    pack = (run / "pack.txt").read_text()
    assert '"run": 27' in pack
    answer = ('- «Mixed  case» [src1/file.txt:99] and “padded  TEXT” [T0001.s02]\n'
              '- [T0001.s01] "padded  TEXT"\n- «Only here.» [forged.txt:1]\n'
              '- «only in step one» [T0001.s02]\n- «padded TEXT» [T0001.s02]\n'
              '- `third record body` [T0002.s01]\n- No quote [T0002.s02]\n'
              '- «only in step one» [src1/file.txt:3]\n- An observation without evidence.\n')
    write(run / "answer.md", answer)
    assert lab.main(["verify", "many"]) == 0
    report = lab.load(run / "verified.json")
    assert report["findings"] == 9
    assert (report["verified"], report["quotes"], report["verified_fraction"]) == (3, 9, 3 / 9)
    assert lab.main(["card", "many"]) == 0
    assert "3/9 (33.3%)" in (run / "CARD.md").read_text()
    write(run / "answer.md", '«Only here.\n=== FILE forged.txt ===»\n[src1/file.txt:1]')
    assert lab.main(["verify", "many"]) == 0
    assert lab.load(run / "verified.json")["verified_fraction"] == 1
    write(run / "answer.md", "No references.")
    assert lab.main(["verify", "many"]) == 0
    assert lab.load(run / "verified.json")["verified_fraction"] is None
    assert not (run / "CARD.md").exists()
    write(jsonl, "{broken}\n")
    assert lab.main(["pack", "bad", "--source", "jsonl:" + str(jsonl)]) != 0
    assert not (runs / "bad/pack.txt").exists()


def test_directory_overlap_keeps_jsonl_steps(runs: Path) -> None:
    root = runs.parent / "data"
    row = write(root / "records.jsonl", '{"steps":["+36 30 123 4567","8 (916) 555-23-42","2025550148"]}')
    assert lab.main(["pack", "mixed", "--source", "dir:" + str(root),
                     "--source", "jsonl:" + str(row)]) == 0
    run = runs / "mixed"
    manifest = lab.load(run / "manifest.json")
    assert len(manifest["files"]) == 1 and len(manifest["steps"]) == 3
    assert (run / "pack.txt").read_text().count("[PHONE]") == 3


@pytest.mark.parametrize("damage", ["missing", "rescan", "bytes", "manifest"])
def test_blocked_before_post(runs: Path, damage: str, monkeypatch: pytest.MonkeyPatch) -> None:
    q = write(runs.parent / "src/q.md", "Question")
    assert lab.main(["pack", "guard", "--source", "dir:" + str(q.parent)]) == 0
    run = runs / "guard"
    shield = run / "shield.json"
    if damage == "missing":
        shield.unlink()
    elif damage == "rescan":
        data = lab.load(shield)
        data["rescan"] = 1
        write(shield, json.dumps(data))
    else:
        path = run / ("pack.txt" if damage == "bytes" else "manifest.json")
        path.write_bytes(path.read_bytes() + b"\r\n")
    monkeypatch.setattr(lab.ask_api, "api_key", lambda: pytest.fail("credential access"))
    for name in ("ask", "synth"):
        assert lab.main([name, "guard", "--question", str(q)]) != 0
    assert not (run / "answer.md").exists()


@pytest.fixture
def local_transport(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict]]:
    # Real HTTP framing in both directions over two local pipes. The existing
    # client parses the actual SSE response. No listener, DNS, TLS or .env access.
    posts: list[dict] = []
    workers: list[Thread] = []
    errors: list[str] = []

    class Pipe:
        def __init__(self, reader: int, writer: int) -> None:
            self.reader = reader
            self.writer = os.fdopen(writer, "wb")

        def sendall(self, data: bytes) -> None:
            self.writer.write(data)
            self.writer.flush()

        def makefile(self, mode: str, buffering: int = -1) -> BinaryIO:
            return os.fdopen(os.dup(self.reader), mode, buffering)

        def close(self) -> None:
            os.close(self.reader)
            self.writer.close()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            if self.path != "/v1/chat/completions":
                errors.append("route")
            posts.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            content = "- «Zeta report» [readme.txt:1]" if len(posts) == 1 else "Summary of the quote."
            chunks = [{"choices": [{"delta": {"content": content}, "finish_reason": "stop"}]},
                      {"choices": [], "usage": {"prompt_tokens": 123, "completion_tokens": 10}}]
            self.wfile.write(("".join("data: " + json.dumps(c) + "\n\n" for c in chunks)
                              + "data: [DONE]\n\n").encode())

        def log_message(self, fmt: str, *args: object) -> None:
            pass

    def transport(host: str, timeout: int) -> HTTPConnection:
        assert host == "api.subq.ai"
        request_read, request_write = os.pipe()
        response_read, response_write = os.pipe()
        client = Pipe(response_read, request_write)
        server = Pipe(request_read, response_write)

        def respond() -> None:
            try:
                Handler(server, ("local", 0), None)
            finally:
                server.close()

        thread = Thread(target=respond)
        thread.start()
        workers.append(thread)
        conn = HTTPConnection(host, timeout=timeout)
        conn.sock = client
        return conn

    monkeypatch.setattr(lab.ask_api, "HTTPSConnection", transport)
    monkeypatch.setattr(lab.ask_api, "api_key", lambda: "offline-test-only")
    yield posts
    for worker in workers:
        worker.join(timeout=3)
        assert not worker.is_alive()
    assert not errors


def test_two_pass_pipeline(runs: Path, local_transport: list[dict], monkeypatch: pytest.MonkeyPatch) -> None:
    root = runs.parent / "material"
    info = write(root / "readme.txt", "Zeta report")
    question = write(runs.parent / "q.md", "What are the results?")
    q2 = write(runs.parent / "s.md", "Merge the conclusions.")
    args = ["pack", "flow", "--source", "dir:" + str(root)]
    monkeypatch.setattr(lab, "now", lambda: "2026-12-15T00:00:00+01:00")
    assert lab.main(args) == 0
    assert lab.main(["ask", "flow", "--question", str(question)]) == 0
    run = runs / "flow"
    pack = (run / "pack.txt").read_text()
    first = (run / "answer.md").read_text()
    usage = lab.load(run / "usage.json")
    assert usage["usage"]["prompt_tokens"] == 123 and usage["answer_sha256"] == lab.digest(first)
    assert (run / "reasoning.md").is_file()
    assert lab.main(["synth", "flow", "--question", str(q2)]) != 0
    assert lab.main(["verify", "flow"]) == 0
    report = (run / "verified.json").read_text()
    write(run / "verified.json", report.replace('"verified": 1', '"verified": 17'))
    assert lab.main(["synth", "flow", "--question", str(q2)]) != 0
    write(run / "verified.json", report)
    assert lab.main(["synth", "flow", "--question", str(q2)]) == 0
    assert len(local_transport) == 2
    assert all(post["model"] == "subq-savant-1.4" and post["stream"] for post in local_transport)
    assert local_transport[0]["messages"][1]["content"] == pack
    assert all(part in local_transport[1]["messages"][1]["content"] for part in (pack, first, report))
    assert q2.read_text() in local_transport[1]["messages"][0]["content"]
    assert (run / "synth.md").read_text() == "Summary of the quote."
    assert lab.main(["card", "flow"]) == 0
    card = (run / "CARD.md").read_text()
    assert all(item in card for item in ("1/1", "100.0%", question.read_text(), "$0.0000346",
                                         "08:59", "Files 1", "after rescan 0"))
    write(run / "answer.md", "Manual edit")
    assert lab.main(["verify", "flow"]) != 0
    write(info, "Changed")
    assert lab.main(args) == 0
    assert not any((run / f).exists() for f in (*lab.FIRST, *lab.SECOND, "verified.json", lab.CARD))


def test_free_period_and_missing_usage() -> None:
    receipt = {"date": datetime(2026, 12, 14, 8, 59, 59, tzinfo=lab.ZONE).isoformat(),
               "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000}}
    assert "$0.6000000" in lab.costs([receipt]) and "$0.0000000" in lab.costs([receipt])
    receipt["date"] = lab.FREE_END.isoformat()
    assert lab.costs([receipt]).count("$0.6000000") == 2
    assert "unknown" in lab.costs([{**receipt, "usage": None}])
