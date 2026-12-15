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

### What is read as a figure

A figure is a number written in digits. `read_figures` reads an answer, a passage and a
question the same way.

| Text | Read as |
|---|---|
| `19 days`, `19.0 days` | 19 |
| `1,299` | 1299 |
| `$1,500`, `50%` | 1500, 50 |
| `90-day` | 90 |
| `9:00` | 9 and 0 |
| `[2]`, a citation marker | Not read |
| `5.2.1`, a section number with two or more dots | Not read |
| `1.` or `2)` at the start of a line, a list number | Not read |
| `two weeks` | Not read |

Two figures match when their values are equal. There is no tolerance and no unit
conversion, because the model writes the answer from the passage.

### Which passages a sentence is checked against

The answer is split into sentences at a full stop, question mark or exclamation mark
followed by white space, and at line breaks. A marker written after the full stop
belongs to the sentence before it.

| The sentence | Its figures must be in |
|---|---|
| Has one or more markers | One of the passages it cites |
| Has no marker | One of the passages the answer cites |

A figure that is in the question or the standalone question is supported in every
sentence. For "Are the 48 sick hours included in my 19 vacation days?", an answer may
repeat 19 when its passage does not hold it.

### Types and functions

```python
# read_figures.py
@dataclass(frozen=True)
class Figure:
    written: str  # as in the text, such as "1,299"
    value: Decimal


def read_figures(text: str) -> list[Figure]: ...


# check_figures.py
@dataclass(frozen=True)
class UnsupportedFigure:
    written: str
    sentence: str  # the sentence of the answer that holds it


def unsupported_figures(
    answer_text: str, citations: Sequence[Citation], questions: Sequence[str]
) -> tuple[UnsupportedFigure, ...]: ...
```

### The evaluation's score

`AnswerScores` gains `figures_supported`: over the cases that got an answer, the share
with no unsupported figure. The report lists each unsupported figure with its case and
its sentence, and says whether the scorer accepted that answer.

### The runtime check

Decided after the evaluation run of step 4. As planned: a setting, `RAG_FIGURE_CHECK`,
off when not given, and a fourth abstention, `unsupported_figure`, decided in
`answer_question` after the citation check.

### What the check gets wrong

- A figure the model works out, such as a sum of two cited figures or "2 weeks" for a
  passage's "14 days", is marked as unsupported.
- A figure of the passage attached to the wrong item is not marked.
- A number written in words is not read, in the answer or in the passage.

## Plan

| Step | Pull request | What it holds | Status |
|---|---|---|---|
| 1 | Documents | This file, the decisions, and CC BY 4.0 for the example handbook and its cases | In review |
| 2 | The check as functions | `read_figures.py` and `check_figures.py` with tests. Nothing calls them yet | Planned |
| 3 | The evaluation's score | `figures_supported` in `evaluate_pipeline.py`, the report and the spec | Planned |
| 4 | None | A run of the example's evaluation against the two real services, to read how often the check marks a right answer | Planned |
| 5 | The runtime check | The setting, the abstention, `answer_question`, the spec and the README | Planned, if step 4 allows |
| 6 | Version | The changelog and the tag | Planned |

## Open questions

None.

## Notes for the next session

Step 1 is in its pull request. Step 2 is next.
