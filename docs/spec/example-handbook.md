# Example handbook

The documents the template's example runs on: a made-up company's employee handbook and
the evaluation's questions. `docs/SPEC.md` is the overview.

The handbook is an example only. No module of the package knows it, and the same
pipeline serves a help centre or a set of contracts when the documents are changed.

## Files

| Path | What it holds |
|---|---|
| `examples/handbook/employee-handbook-v1.1.md` | The handbook, one Markdown file |
| `examples/handbook/employee-handbook-v1.1.pdf` | The same handbook as a PDF, for reading |
| `examples/handbook/split_handbook_into_chapters.py` | The script that writes the handbook's chapters as files |
| `examples/handbook/chapters/` | One Markdown file per top-level heading of the handbook, the folder that is indexed |
| `examples/handbook/eval_cases.jsonl` | The evaluation's questions, one case per line |
| `examples/handbook/README.md` | That the handbook and the cases are made up, their license and how to credit them |
| `examples/handbook/LICENSE` | The CC BY 4.0 license, for the handbook, its chapters and the cases |

The handbook was written once with a language model and is committed. The repo holds no
code that writes it, and no test reads it.

The handbook comes as one file, and each chapter is indexed as its own document. Cutting
at the top-level headings is a choice made for this handbook, in its script, and not in
the pipeline, which indexes whatever files are in the folder it is given. The script
gives each file front matter with its id, such as `TVS-HB-001-ch05`, and replaces the
files of `chapters/` each time it runs, so a chapter the handbook drops leaves no file.

## The text

| Property | Value |
|---|---|
| Length | 50 pages, about 19,000 words |
| Documents | 17: the 13 chapters, the cover, the document control page, the contents and the policy finder |
| Sections | 13 numbered chapters, with 96 numbered subsections such as `5.2.1` |
| Longest paragraph | 1,200 characters, the chunk size |

- The company and its name are made up. The text holds no real person's name, no real
  email address and nothing shaped like a key, because the repo's secret scan reads it.
- An answer cites a section by its number and title, such as `TVS-HB-001-ch05, 5.2.1
  Annual vacation entitlement`. Page numbers are not used, because they move with the layout.
- Numbers are written as digits.
- The values are unusual ones, such as 19 vacation days and not 15, so an answer taken
  from the model's memory of other handbooks is visibly wrong.
- Some facts are stated in more than one section, as in a real handbook. For example,
  sections 8.2 and 9.5 both give the 1-hour deadline for reporting a security
  incident. The contents and the policy finder name sections and hold no facts.

## What the handbook must contain

| What the example shows | What the handbook holds for it |
|---|---|
| A cited answer | Section 5.2.1 states the vacation days of a new employee in one paragraph |
| An answer from two sections | One question needs a fact from each of two sections, so its answer has two citations |
| A document deleted | The vacation days of chapter 5 appear in no other chapter |
| A follow-up question | Section 5.2.1 states the vacation days from the fifth employment anniversary. Section 6.4 states how much of the company's retirement match is vested after five years, so "And after five years?" finds the wrong passage unless it is rewritten |
| A question the handbook cannot answer, off its topics | At least three topics the handbook never mentions. These stop at the threshold |
| A question the handbook cannot answer, on one of its topics | At least three topics that are covered without the detail asked for, such as parking that is offered with no price given. These pass retrieval, and the model abstains |

## The evaluation's questions

| Kind of case | At least |
|---|---|
| A first question the handbook answers | 12 |
| A follow-up, with its earlier turns written out | 4 |
| A question off the handbook's topics | 3 |
| A question on a topic, without the detail in the handbook | 3 |

Each case that the handbook answers names the chapter's document id and a quote from
the paragraph that holds the fact, and the text the answer must hold. Where the
handbook states the fact in more than one section, the case names each of them. A case
the handbook cannot answer names neither.

## The walkthrough

The README's walkthrough runs against the two real services, by hand:

1. Index `examples/handbook/chapters/`.
2. Ask the vacation question, and get an answer that cites section 5.2.1.
3. Ask "And after five years?", and get the answer for vacation.
4. Ask a question off the handbook's topics, and get an abstention at the threshold.
5. Ask a question on a topic without the detail, and get an abstention by the model.
6. Delete chapter 5, `TVS-HB-001-ch05`, ask the vacation question again, and get an
   abstention. A question on another chapter is still answered.
