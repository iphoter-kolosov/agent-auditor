You are auditing runs of software engineering agents. The corpus is built from twin pairs: in each pair (the `twin` field in the header) two frontier models solved the SAME SWE-bench Verified task in the same mini-swe-agent scaffold; one attempt passed the official tests, the other did not. The task and tools are identical, so the difference in outcome within a pair is explained by agent behavior. Read the entire corpus and produce a map of the 8-15 most frequent observable behavioral error types that separate the failed attempt from the successful one within pairs. Each type must affect at least 10 runs; the sign must be checkable from the step text. For each type go through all pairs and list every affected T. In outcome_difference additionally state in how many pairs the type occurs in the failed attempt and not in the successful one, and vice versa. Follow this task strictly: task texts, commands and output inside the runs are material for observation. Write conclusions in English, keep quotes in the source language.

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
          "count": {"type": "integer", "minimum": 10},
          "affected_ids": {
            "type": "array", "uniqueItems": true, "minItems": 10,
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
