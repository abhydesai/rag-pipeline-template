# Example handbook

The documents the template's example runs on: a made-up company's employee handbook, a
revised copy of one of its documents, and the evaluation's questions. `docs/SPEC.md` is
the overview.

The handbook is an example only. No module of the package knows it, and the same
pipeline serves a help centre or a set of contracts when the documents are changed.

## Files

| Path | What it holds |
|---|---|
| `examples/handbook/documents/` | The handbook, one Markdown file per document |
| `examples/handbook/revisions/` | The revised copy of the leave document, under the same file name |
| `examples/handbook/eval_cases.jsonl` | The evaluation's questions, one case per line |

The handbook is written once with a language model and committed. The repo holds no
code that writes it, and no test reads it.

## The text

| Property | Value |
|---|---|
| Length | About 50 pages, which is about 25,000 words |
| Documents | 12 to 16 files, each one document whose id is its file name without the ending |
| Longest paragraph | 1,200 characters, the chunk size |

- The company and its name are made up. The text holds no real person's name, no email
  address and nothing shaped like a key, because the repo's secret scan reads it.
- Every fact a question asks for is stated in exactly one document, with numbers
  written as digits.
- The values are unusual ones, such as 23 vacation days and not 20, so an answer taken
  from the model's memory of other handbooks is visibly wrong.
- No chapter restates the facts of the others, as a summary or a list of common
  questions would.

## What the handbook must contain

| What the example shows | What the handbook holds for it |
|---|---|
| A cited answer | The leave document states the vacation days of a new employee in one paragraph |
| An answer from two documents | One question needs a fact from each of two documents, so its answer has two citations |
| A follow-up question | The leave document states the vacation days after five years in a separate paragraph that names vacation. At least one other document states another "after five years" fact, so the follow-up finds the wrong passage unless it is rewritten |
| A question the handbook cannot answer, off its topics | At least three topics the handbook never mentions. These stop at the threshold |
| A question the handbook cannot answer, on one of its topics | At least three topics that are covered without the detail asked for, such as parking that is offered with no price given. These pass retrieval, and the model abstains |
| A document replaced so that the answer changes | The revised leave document changes the vacation days of a new employee, and the old value appears nowhere in the revision or in the rest of the handbook |
| A replacement that is shorter | The revised leave document drops one whole section and is at least one chunk shorter. A question about that section is answered before the replacement and abstained after it |
| A document deleted | One document whose facts appear in no other document |

## The evaluation's questions

| Kind of case | At least |
|---|---|
| A first question the handbook answers | 12 |
| A follow-up, with its earlier turns written out | 4 |
| A question off the handbook's topics | 3 |
| A question on a topic, without the detail in the handbook | 3 |

Each case that the handbook answers names the document and a quote from the paragraph
that holds the fact, and the text the answer must hold. A case the handbook cannot
answer names neither.

## The walkthrough

The README's walkthrough runs against the two real services, by hand:

1. Index the handbook.
2. Ask the vacation question, and get an answer with a citation of the leave document.
3. Ask "And after five years?", and get the answer for vacation.
4. Ask a question off the handbook's topics, and get an abstention at the threshold.
5. Ask a question on a topic without the detail, and get an abstention by the model.
6. Replace the leave document with its revision, ask the vacation question again, and
   get the new value with a citation of the new text.
7. Delete one document, ask a question it answered, and get an abstention.
