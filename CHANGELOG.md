# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

## 2026-12-17

- A new setting, `RAG_SEARCH_MODE`, gives the search mode: `vector`, `bm25` or
  `hybrid`, and `vector` when it is not given.
- `RAG_MIN_SCORE` may be left out. Every retrieved chunk is then given to the model,
  and the evaluation's report leaves out `stopped_at_threshold`. `RAG_MIN_SCORE` given
  with a mode other than `vector` is refused. `Pipeline.min_score` and
  `Settings.min_score` may be `None`, and `format_report` takes `has_threshold`, which
  is true when not given.

- A replace deletes the document's chunks and then upserts the new ones, so a search
  never finds chunks of two versions together. Between the two requests the document
  is missing, and after a failed upsert it stays missing until it is indexed again.
  The delete is by a metadata filter, which needs a retrieval service that has the
  delete by a filter: `retrieval-service-template` from version 2026-12-17.
- `ChunkStore.delete` takes a document's id in place of a list of chunk ids and
  returns the number of chunks deleted. A store written for the earlier interface
  needs this change.

## 2026-12-15

- The evaluation has a new score, `figures_supported`: the share of answers in which
  every number is in a passage its sentence cites. The report lists each figure that is
  not, with its case and its sentence. `read_figures.py` and `check_figures.py` hold the
  check, which makes no model call.
- The example's handbook and the evaluation's cases are under CC BY 4.0, in
  `examples/handbook/LICENSE`. `examples/handbook/README.md` says how to credit them.
  The code stays under MIT.
- An "At scale" section in `docs/SPEC.md`, with a short one in the README: what
  breaks first as the pipeline grows, the sign of it, and where each fix attaches.
- A code of conduct, a contributing guide, a security policy, issue forms and a pull
  request template, from agent-repo-template 2026-12-06.1.
- A case's relevant fact can list every passage that states it, as
  `{"any_of": [...]}`, and any one of them counts for recall, reciprocal rank and
  citations. Four of the example's cases name each section of the handbook that
  states their fact.

## 2026-12-06.1

- The review workflow, `.github/workflows/review-pull-requests.yaml`, is removed. A
  pull request is reviewed by hand before the merge, as `docs/agents/REVIEW.md`
  describes.
- The example handbook's section 1.5 and acknowledgment name version 1.1, effective
  July 1, 2027, as its cover does.

## 2026-12-06

The first version.

- The data types, the chunker that cuts at headings, and indexing, replacing and
  deleting a document by its id. The reader takes a document's id from its front
  matter.
- The chunk store over the retrieval service and the chat model over the LLM gateway.
- Rewriting a follow-up question and answering a question with citations or an
  abstention.
- The evaluation, the settings from the environment and the commands `index`,
  `delete`, `chat` and `evaluate`.
- The example: a made-up company's employee handbook, indexed as one document per
  chapter, and 36 evaluation cases. The README gives the run against the two services
  and its report.
