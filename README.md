# Agent Auditor

**Read an entire corpus of AI-agent trajectories in one call. Find where successful and failed attempts diverge. Every quote is checked against the source.**

Agent Auditor is a tool for teams that evaluate or build coding agents. Given a few hundred thousand to millions of tokens of agent trajectories (every command, every tool output, every edit), it hands the **whole corpus** to SubQ Savant (`subq-savant-1.4`, `https://api.subq.ai/v1`) in a single request and asks one question that only a whole-corpus read can answer: *in each pair of attempts at the same task, at which step did the failed attempt go a different way?* The answer comes back as structured JSON with literal quotes, and a verifier then checks every quote character by character against the step it cites. Quotes that are not in the source are flagged, not trusted.

## Why a long context beats RAG and chunking here

The signal that matters for agent evaluation is a **difference between two trajectories**. Success and failure on the same task usually share most of their steps: same repository, same setup commands, same test runs. The divergence is one decision, such as editing one of two symmetric code paths, patching the symptom instead of the layer that owns it, or finishing without running the test that covers the change.

- Chunk-by-chunk reading (RAG, map-reduce summaries) sees each trajectory, or each slice of one, alone. A chunk of a failed run looks like a chunk of a successful one. The difference exists only across the pair, and across the 45 pairs taken together.
- Retrieval needs a query. "Where do failures diverge from successes" has no keyword to retrieve on; you would retrieve the habits both groups share (installing packages, running tests).
- Counting needs the whole corpus. "How many of the 90 runs show this behavior, and in how many failed-only pairs?" is a statement about all runs at once. A retrieval top-k cannot support it.

With a multi-million-token window the corpus does not have to be sliced. We have **not** run a RAG baseline head to head; the argument above is structural, and the numbers below only show what the single-call approach achieves and how reliably its quotes check out.

## What it does

1. **Pack** (`auditor/fetch_twins.py`): builds a corpus of twin pairs from the public dataset [`tarsur385/swev-trm-trajectories-25models`](https://huggingface.co/datasets/tarsur385/swev-trm-trajectories-25models) (MIT): SWE-bench Verified, frontier models, same task, one run resolved and one not. Each run becomes a record `=== T0007 {...} ===` with numbered steps `[T0007.s12] assistant chars=481`. Step references are stable and machine-checkable. Selection is seeded and deterministic (seed 42), balanced across models, and whole runs only (no truncation inside a run; runs over 120,000 characters are skipped).
2. **Shield** (`shield/`): secrets, emails and phone numbers are redacted before anything leaves the machine (see below).
3. **Ask** (`auditor/ask_api.py`): one streaming `POST /v1/chat/completions` with the whole corpus in the user message and the question plus a JSON Schema in the system message.
4. **Verify** (`auditor/verify.py`): parses the JSON answer, and for each cited `ref` + `quote` checks that the quote is a literal substring of that step's body. It recomputes per-type frequencies from the listed run ids, split by resolved and unresolved, and writes `verified.json` and a Markdown report.

### The exact call

```
POST https://api.subq.ai/v1/chat/completions      (streaming SSE, stream_options.include_usage = true)
model:    subq-savant-1.4
messages: [ {role: system, content: <question + JSON Schema>},
            {role: user,   content: "Corpus: N=90, resolved=45, unresolved=45.\n\n<whole corpus>"} ]
```

No chunking, no retrieval, no second pass, no automatic retries. One request, a 30 minute wall-clock cap; the stream must end with `[DONE]` and `finish_reason: stop`, otherwise the run is rejected as incomplete.

| Recorded run | Records | Steps | Prompt tokens (reported by the API) | Completion tokens | POST body |
|---|---:|---:|---:|---:|---:|
| **`twins3-en`** (point of divergence, English) | 90 | 8,701 | **1,730,707** | 42,966 (39,494 reasoning) | 6.5 MB |
| `twins1` (failure map) | 90 | 8,701 | **1,730,840** | 62,804 | 6.5 MB |
| `twins2` (point of divergence) | 90 | 8,701 | **1,730,934** | 57,235 (53,020 reasoning) | 6.5 MB |

At the list price printed in the Savant lab card of this repo ($0.10 per 1M input tokens, $0.50 per 1M output tokens) one such run is about $0.20. Both recorded runs were made inside the free period.

## The shield: two layers, nothing is sent unless the rescan is zero

Trajectories and private corpora contain things that must not leave the machine. `shield/` implements:

- **Layer A, rules** (`shield/pack.py`, `shield/lab_shield.py`): secret-store paths are never read (`.env*`, `*.pem`, `*.key`, `.ssh`, `.aws`, credential and token files, folders called `secrets`, `client` or `customer`); symlinks and binary files are skipped; key patterns (provider keys, GitHub tokens, Slack, AWS, Google, Telegram, PEM private keys), `password = "..."` style assignments, emails and phone numbers are replaced by labels.
- **Layer B, [detect-secrets](https://github.com/Yelp/detect-secrets) 1.5.0**: scans the exact final corpus text in a temporary file with the default plugins plus both entropy detectors, also on long bare base64/hex strings. Hits are masked, then the text is **scanned again**.
- **Gate**: the corpus is marked usable only if the rescan finds `0`. The SHA-256 of the corpus and manifest are bound to that verdict, and the API client refuses a corpus whose hash does not match. If a rescan finds anything, the previous approval is revoked. Tests cover this ("blocked before POST").

The twin-pair corpus is public data, so `fetch_twins.py` applies only layer A (`pack.py` redaction). The full two-layer gate is applied by the generic corpus CLI `shield/savant_lab.py` (`pack` / `ask` / `verify` / `synth` / `card`) for private material. In the recorded field-analysis run on 1.3 MB of public competition notebooks, layer A removed 21 phone-like strings, layer B reported 105 candidates (secret-keyword, base64 and hex entropy), all masked, and the rescan was **0** (`results/ple-field/shield.json`).

## Verification of every quote

The model is told to return quotes as short verbatim fragments of the cited step. The verifier does not trust that:

- `quote in step_body` must hold literally: case, whitespace, punctuation, no ellipses.
- A quote pointing at a nonexistent step, or empty, is `not_found`.
- The model's own frequencies are discarded; counts are recomputed from the listed run ids that exist in the corpus, and mismatches are printed as warnings.
- Each type needs verified quotes from at least three different runs, or a warning is raised.

The offline demo re-runs this check on the recorded answers and also shows that a forged quote is rejected.

## Results (recorded runs)

Corpus: 45 twin pairs (90 runs, 8,701 steps, about 1.8M estimated tokens): the same SWE-bench Verified task, one resolved and one failed attempt by different frontier models.

| Run | Question | Types found | Quotes verified | Notes |
|---|---|---:|---:|---|
| **`twins3-en`** (flagship) | Point of divergence inside each pair; English question, English answer | 8 | **48 / 52 (92.3%)** | 4 quote checks failed, all mis-cited references (see limitations). |
| `twins2` | Same question in Russian (Russian-language answer) | 8 | 55 / 62 (88.7%) | History. 7 quote checks failed. |
| `twins1` | Most frequent behavioral error types separating failed from successful attempts | 8 | 26 / 26 (100%) | History. Types are real but nearly generic: the largest success-vs-fail gap for any type is 11 percentage points. |

The 8 divergence types of `twins3-en` (`results/twins3-en/`; each type: 4 of 45 failed attempts, 0 of 45 resolved ones; evidence quotes both attempts of a pair):

| # | Divergence type | Failed runs | Quotes verified |
|--:|---|--:|--:|
| 1 | One-site fix leaves a parallel call path on the old value | 4 | 6/6 |
| 2 | Reused constructor/helper whose contract only holds for the reported input | 4 | 6/6 |
| 3 | Bypassed or loosened the failing value instead of normalizing the operands | 4 | 7/8 |
| 4 | Edits spread into shared infrastructure beyond the reported module | 4 | 6/6 |
| 5 | Degenerate repetition of an unparseable tool call | 4 | 5/5 |
| 6 | Submitted after a smoke test or an abandoned build | 4 | 3/5 |
| 7 | Patched the caller instead of the shared mutating component | 4 | 7/8 |
| 8 | Submitted patch.txt with unrelated environment-compatibility edits | 4 | 8/8 |

The Russian-language `twins2` run found a similar set (results/twins2/, English names in `names_en.json`).

Iteration history is in `results/attempts.csv`: the first question (`v1`, `v2`) produced generic habits, `twins1` showed those habits do not separate the groups, and `twins2` changed the question to the divergence point, which is the question a whole-corpus read is built for. `twins3-en` repeated it with an English question and answer; its first attempt (`twins3-en-prose`) omitted the JSON schema, Savant answered in prose and the verifier could not parse it, so it is recorded as a failed iteration and its files are not included.

A third recorded run, `results/ple-field/`, applied the same pipeline to a different kind of corpus (public notebooks of a Kaggle agent-benchmark competition, 442,974 prompt tokens, 39 of 40 quotes confirmed by direct check). Only its shield report, usage and verification summary are included; the analysis text itself is not published.

## Honest limitations

- **One dataset, one run each.** 45 pairs of SWE-bench Verified from one public dataset. No repeats, so we cannot give a variance. A live re-run will not return identical types.
- **The verifier proves quotes, not conclusions.** A verified quote shows the model did not invent text. It does not prove the type name is the right explanation. Whether the failed attempt really diverged *there* is for a human reader.
- **"Only in failed attempts" is partly by construction.** In `twins3-en` and `twins2` the listed run ids are the failed attempts of the pairs, so all 8 types appear on the failed side; the evidence for each type also quotes the successful twin so you can see what it did differently.
- **92.3% is not 100%.** Four quote checks in `twins3-en` failed; checked against the corpus afterwards, all four quotes exist in the corpus but not in the cited step: one is in the adjacent step (`T0003.s69` vs `s70`), one two steps away (`T0032.s16` vs `s14`/`s15`), two elsewhere in the same run (`T0053.s7` vs `s12`, `T0070.s135` vs `s75`/`s77`). None is invented; they are mis-cited step numbers. In `twins2`, 7 checks failed (3 adjacent step, 3 other run, 1 nowhere). Failed checks are flagged, never silently accepted.
- **Types are narrow.** Each type covers 4-5 pairs of 45; the map is a lead list for review, not a complete taxonomy of failures.
- **Completeness is not checked.** The tool verifies what the model cites, not what it missed.
- **No RAG baseline** was run; the comparison to chunking is an argument, not a measurement.
- **Language of the older runs.** `twins1` and `twins2` were asked in Russian and answered in Russian (`results/*/question.ru.md`; English names in `names_en.json`). The flagship `twins3-en` is fully English. `auditor/question_diverge.md` is the exact `twins3-en` question.
- The corpus is capped at 120,000 characters per run and about 1.8M tokens; very long trajectories are skipped, which biases toward shorter runs.
- Linux only (uses `fcntl`, `SIGALRM`).

## Reproduce

Python 3.10+. The demo and the auditor itself use only the standard library. `detect-secrets` is needed for the shield, `pytest` for tests (`requirements.txt`).

### Offline demo (no API key, no network)

```bash
./demo/run_demo.sh
```

It replays the recorded Savant runs (`twins3-en` first, then `twins2`, `twins1`) from `results/`: for each recorded quote it looks the quote up in the cited step text (`results/*/cited_steps.json`, cut from the exact corpus the model read; corpus SHA-256 `1b182c26...` is recorded in `usage.json`), recomputes the verdict independently, and compares it with the recorded one. It then corrupts one quote to show the checker rejects it, and prints the shield report.

### Live run (needs a SubQ key)

```bash
export SUBQ_API_KEY=...                      # never commit it

# 1. put the public dataset files train.json and val.json into data/hf-source/
#    (download tarsur385/swev-trm-trajectories-25models from Hugging Face)
python3 auditor/fetch_twins.py --src data/hf-source --data data     # builds data/pack.txt (~1.8M tokens)

# 2. build the request locally without sending anything
python3 auditor/ask_api.py --dry --pack data/pack.txt --question auditor/question_diverge.md

# 3. one streaming request to Savant, then verify every quote
python3 auditor/ask_api.py --pack data/pack.txt --question auditor/question_diverge.md
python3 auditor/verify.py  --pack data/pack.txt      # writes runs/live/{answer.md,verified.json,report.md,usage.json}
```

For your own corpus (your agent's logs, any JSONL of runs), `shield/savant_lab.py pack <name> --source jsonl:<file>` builds a shielded, step-indexed corpus; `ask` and `verify` then work on it with the same literal check. Use `auditor/question_diverge.md` as a template for the question and keep the output schema: the verifier relies on it.

### Tests

```bash
python3 -m pytest -q tests          # 19 tests, no network, no key
```

Tests cover the corpus format and parser, deterministic pair selection, the literal quote checker, the SSE stream decoder (including broken and truncated streams), and the shield: redaction of keys, forbidden paths, rescan failure revoking an approval, and "blocked before POST" using a local HTTP server instead of the real API.

## Layout

```
auditor/    corpus format, pair builder, Savant client (stdlib only), verifier, offline replay, questions
shield/     two-layer shield (rules + detect-secrets), generic corpus CLI with step/file-indexed packs
results/    recorded runs: question, answer, verification summary, usage, cited steps
demo/       run_demo.sh (offline)
tests/      pytest suite
```

## License

MIT. The trajectory dataset used in the recorded runs is MIT-licensed by its authors; it is not redistributed here beyond the short cited step texts needed to re-check the quotes.
