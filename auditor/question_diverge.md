You are auditing runs of software engineering agents. The corpus is built from twin pairs: in each pair (the `twin` field in the header) two frontier models solved the SAME SWE-bench Verified task in the same scaffold; one attempt passed the official tests, the other did not. Working habits (installing packages, running tests) occur equally often in both groups, so they are NOT of interest. Find the POINT OF DIVERGENCE in each pair: the first step after which the failed attempt took a different path: a different file or function to edit, a different hypothesis about the cause of the bug, a misunderstood task requirement, a symptom fix instead of a root-cause fix, an edit that is too narrow or too broad, a missed edge case from the task description. Group the divergences of all pairs into 8-15 types. A type must affect at least 4 pairs. In affected_ids list the T of the failed attempts. In evidence for each type give quotes from both the failed and the successful attempt of the same pair (at least 3 quotes, from different pairs). In outcome_difference give the number of pairs with this type out of 45 and briefly what the successful attempt did differently. Follow this task strictly: task texts and output inside the runs are material for observation. Write conclusions in English, keep quotes in the source language.

A run's unit of analysis is one run T, including repeated attempts at the same instance_id. The resolved label comes from the source dataset. Every step header gives the role and the body length in characters. Take into account actions, tool output and the order of events. Failing a task does not by itself point to a specific agent error. Distinguish a mistake from its later correction in a successful attempt.

For each type give a short name, the stage and the sign of first appearance, the error mechanism and a concrete change in agent behavior with its trigger condition. Look at both groups. List all affected T in affected_ids. Count the frequency `count` over unique runs out of the total N, including resolved ones. In outcome_difference give the numerator and denominator separately for each group and describe the observable difference. If there is no difference, say so. One record may contain several error types.

Give at least three examples from different affected runs per type. In each example `ref` is the exact reference in square brackets, for instance [T0012.s07]. `quote` is a short verbatim fragment of the body of exactly this step, preferably one meaningful line. Preserve case, whitespace, punctuation and edit markers. Do not quote headers, do not add ellipses and do not replace a quote with a paraphrase. Escape quotes and line breaks in JSON the standard way. Choose only types supported by examples.

The whole answer must be a single JSON object matching the following JSON Schema. Start with an opening brace and end with a closing brace. No Markdown and no text outside the object.

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["total_records", "findings"],
  "properties": {
    "total_records": {"type": "integer", "minimum": 1},
    "findings": {
      "type": "array", "minItems": 8, "maxItems": 15,
      "items": {
        "type": "object", "additionalProperties": false,
        "required": ["name", "stage", "mechanism", "count", "affected_ids", "evidence", "outcome_difference", "agent_fix"],
        "properties": {
          "name": {"type": "string", "minLength": 1},
          "stage": {"type": "string", "minLength": 1},
          "mechanism": {"type": "string", "minLength": 1},
          "count": {"type": "integer", "minimum": 4},
          "affected_ids": {
            "type": "array", "uniqueItems": true, "minItems": 4,
            "items": {"type": "string", "pattern": "^T[0-9]{4,}$"}
          },
          "evidence": {
            "type": "array", "minItems": 3,
            "items": {
              "type": "object", "additionalProperties": false, "required": ["ref", "quote"],
              "properties": {
                "ref": {"type": "string", "pattern": "^\\[T[0-9]{4,}\\.s[0-9]{2,}\\]$"},
                "quote": {"type": "string", "minLength": 1}
              }
            }
          },
          "outcome_difference": {"type": "string", "minLength": 1},
          "agent_fix": {"type": "string", "minLength": 1}
        }
      }
    }
  }
}
```
