#!/usr/bin/env python3
"""One streaming request to Savant. --dry builds the same request locally."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import sys
from collections.abc import Iterable, Iterator
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from corpus import PACK, ROOT, RUN, compact, parse_pack, pretty, publish, read_pack, tokens

MODEL = "subq-savant-1.4"
TIMEOUT = 30 * 60


def api_key() -> str:
    key = os.environ.get("SUBQ_API_KEY", "").strip()
    if not key or any(c.isspace() for c in key):
        raise ValueError("SUBQ_API_KEY environment variable is not set")
    return key


def events(lines: Iterable[bytes]) -> Iterator[str]:
    fields: list[str] = []
    for raw in lines:
        line = raw.decode("utf-8").rstrip("\r\n")
        if not line and fields:
            yield "\n".join(fields)
            fields.clear()
        elif line.startswith("data:"):
            fields.append(line[5:].removeprefix(" "))
    if fields:
        yield "\n".join(fields)


def collect_stream(lines: Iterable[bytes]) -> tuple[str, str, dict | None]:
    answer: list[str] = []
    reasoning: list[str] = []
    usage = None
    finish = None
    for event in events(lines):
        if event == "[DONE]":
            break
        try:
            chunk = json.loads(event)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed SSE event: {event}") from exc
        if not isinstance(chunk, dict) or chunk.get("error") or not ("choices" in chunk or "usage" in chunk):
            raise ValueError(event)
        if chunk.get("usage") is not None:
            usage = chunk["usage"]
            if not isinstance(usage, dict):
                raise ValueError(f"Invalid usage: {event}")
        for choice in chunk.get("choices", []):
            if choice.get("index", 0) != 0:
                continue
            message = choice.get("message")
            delta = message if message is not None else choice.get("delta", {})
            for dest, key in ((answer, "content"), (reasoning, "reasoning")):
                value = delta.get(key)
                if isinstance(value, str):
                    if message is not None:  # A final snapshot can repeat earlier deltas.
                        dest.clear()
                    dest.append(value)
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    else:
        raise ValueError("Stream ended before [DONE]")
    content = "".join(answer)
    if finish not in (None, "stop") or not content.strip():
        raise ValueError(f"Incomplete answer, finish_reason={finish!r}, answer chars {len(content)}")
    return content, "".join(reasoning), usage


def deadline(_signum: int, _frame: object) -> None:
    raise TimeoutError("30 minute limit for the Savant request exceeded")


def request_once(body: bytes, key: str) -> tuple[str, str, dict | None]:
    # http.client issues no automatic retries or redirects. The wall clock cap also
    # covers streams that send keepalives forever without hitting a socket timeout.
    conn = HTTPSConnection("api.subq.ai", timeout=TIMEOUT)
    previous = signal.signal(signal.SIGALRM, deadline)
    signal.alarm(TIMEOUT)
    status = "no response"
    try:
        conn.request("POST", "/v1/chat/completions", body, {
            "Authorization": f"Bearer {key}", "Content-Type": "application/json",
            "Accept": "text/event-stream",
        })
        with conn.getresponse() as response:
            status = str(response.status)
            if response.status != 200 or response.headers.get_content_type() != "text/event-stream":
                raise ValueError(response.read().decode("utf-8", errors="replace"))
            return collect_stream(response)
    except (OSError, HTTPException, ValueError, TypeError, AttributeError) as exc:
        raise ValueError(f"SubQ HTTP {status}: {str(exc).replace(key, '[REDACTED]')}") from None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--pack", type=Path, default=PACK)
    parser.add_argument("--out-dir", type=Path, default=RUN)
    parser.add_argument("--question", type=Path, default=ROOT / "question_twins.md")
    args = parser.parse_args()
    try:
        pack = read_pack(args.pack)
        outcomes, _ = parse_pack(pack)
        question = args.question.read_text(encoding="utf-8")
        n = len(outcomes)
        solved = sum(outcomes.values())
        user = f"Corpus: N={n}, resolved={solved}, unresolved={n-solved}.\n\n{pack}"
        body = compact({"model": MODEL, "stream": True, "stream_options": {"include_usage": True},
                        "messages": [{"role": "system", "content": question},
                                     {"role": "user", "content": user}]}).encode("utf-8")
        estimate = tokens(len(question) + len(user))
        print(f"{n} records, corpus ~{tokens(len(pack))} tokens, input ~{estimate} tokens, "
              f"POST body {len(body)} bytes", flush=True)
        if args.dry:
            return 0
        content, reasoning, usage = request_once(body, api_key())
        receipt = {"model": MODEL, "records": n, "estimated_prompt_tokens": estimate,
                   "pack_sha256": hashlib.sha256(pack.encode("utf-8")).hexdigest(),
                   "answer_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                   "usage": usage}
        publish(args.out_dir, {"reasoning.md": reasoning, "usage.json": pretty(receipt),
                               "answer.md": content})
    except (OSError, ValueError, KeyError) as exc:
        print(f"ask_api: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
