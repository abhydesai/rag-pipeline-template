# Check an answer's figures against the cited passages

Status: in progress

## What and why

A valid citation shows that a passage was given to the model. It does not show that the
passage supports the claim. This work adds a figure check: each number in a sentence of
an answer must be in a passage that the sentence cites. It needs no model call.

The check covers numbers only. A claim in words, and a number from the passage attached
to the wrong item, are not caught.

The check is first a score of the evaluation, which shows how often it marks a right
answer. It becomes a fourth way to abstain only if that is rare.

## Spec

### The check

Built in step 2. "The figure check" in `docs/spec/pipeline.md` holds what is read as a
figure, which passages a sentence is checked against, and the types and functions.

### The evaluation's score

Built in step 3. "The evaluation" in `docs/spec/pipeline.md` holds `figures_supported`
and what the report lists.

### The runtime check

Decided after the evaluation run of step 4. As planned: a setting, `RAG_FIGURE_CHECK`,
off when not given, and a fourth abstention, `unsupported_figure`, decided in
`answer_question` after the citation check.

## Plan

| Step | Pull request | What it holds | Status |
|---|---|---|---|
| 1 | Documents | This file, the decisions, and CC BY 4.0 for the example handbook and its cases | Merged, pull request 21 |
| 2 | The check as functions | `read_figures.py` and `check_figures.py` with tests. Nothing calls them yet | Merged, pull request 22 |
| 3 | The evaluation's score | `figures_supported` in `evaluate_pipeline.py`, the report and the spec, with the fixes from the review of step 2 | Merged, pull request 23 |
| 4 | None | A run of the example's evaluation against the two real services, to read how often the check marks a right answer | Done, 2026-12-15 |
| 5 | The runtime check | The setting, the abstention, `answer_question`, the spec and the README | Planned, if step 4 allows |
| 6 | Version | The changelog and the tag | Planned |

## The run of step 4

The example's 36 cases, once, on 2026-12-15, with `openai/gpt-6-luna` behind the
gateway's `default` route.

| What | Count |
|---|---|
| Answers with text | 28 |
| Answers the check named a figure in | 1 |
| Of those, answers that were right | 1 |
| Answers the scorer refused | 2 |
| Of those, answers the check named a figure in | 0 |

The check named one figure, and its answer was right. The answer worked the figure
out: `vacation-parttime` gave 91.2 hours as 152 × 24 ÷ 40, and the passage holds 152,
24 and 40 but not 91.2. Neither of the two refused answers held a wrong figure, so the
run shows no wrong answer that the check would have stopped.

## Open questions

Whether to build step 5. As a runtime check it would abstain on an answer that works
a figure out from the passage's figures.

## Notes for the next session

Steps 1 to 3 are merged and step 4 is run. Step 5 waits for the open question.
