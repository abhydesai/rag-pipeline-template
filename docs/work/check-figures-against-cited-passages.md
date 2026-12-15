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

`AnswerScores` gains `figures_supported`: over the cases that got an answer, the share
with no unsupported figure. The report lists each unsupported figure with its case and
its sentence, and says whether the scorer accepted that answer.

### The runtime check

Decided after the evaluation run of step 4. As planned: a setting, `RAG_FIGURE_CHECK`,
off when not given, and a fourth abstention, `unsupported_figure`, decided in
`answer_question` after the citation check.

## Plan

| Step | Pull request | What it holds | Status |
|---|---|---|---|
| 1 | Documents | This file, the decisions, and CC BY 4.0 for the example handbook and its cases | Merged, pull request 21 |
| 2 | The check as functions | `read_figures.py` and `check_figures.py` with tests. Nothing calls them yet | In review |
| 3 | The evaluation's score | `figures_supported` in `evaluate_pipeline.py`, the report and the spec | Planned |
| 4 | None | A run of the example's evaluation against the two real services, to read how often the check marks a right answer | Planned |
| 5 | The runtime check | The setting, the abstention, `answer_question`, the spec and the README | Planned, if step 4 allows |
| 6 | Version | The changelog and the tag | Planned |

## Open questions

None.

## Notes for the next session

Step 1 is merged. Step 2 is in its pull request. Step 3 is next.
