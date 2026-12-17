# Proposed

A dated list of what has been proposed for this repo and not yet agreed: a feature, a
fix or a change that someone raised and that may or may not be done.

## Keeping this list

- Add an entry when something is proposed and put off, so that it is not forgotten.
- Add new entries at the end.
- When the user agrees to a proposal, create its file in `docs/work/` and delete the
  entry here.
- When the user turns a proposal down, add an entry to `docs/DECISIONS.md` and delete
  the entry here.
- Before proposing something, search this file for an earlier entry on it.

## Entry format

```markdown
### YYYY-MM-DD: what is proposed, in one sentence

- Why: the reason, in a sentence or two.
```

## List

### 2026-12-17: a document's earlier chunks are removed with a delete by filter, once the retrieval service has one

- Why: a replace is an upsert and then a delete of a fixed range of ids. Between the two
  requests, and after a delete that fails, a search finds the new chunks and what is left
  of the earlier version together. The range also caps a document at 1,000 chunks. This
  would replace the 2026-12-05 entry on deleting a fixed range of ids in
  `docs/DECISIONS.md`.

### 2026-12-17: the score threshold is optional, so that the search mode is a setting

- Why: the threshold is the reason the pipeline searches in vector mode only, since a
  hybrid score cannot take one. Search by words matters for names, codes and clause
  numbers, and the model's own decline already catches a passage that lacks the answer.
  This would replace the 2026-12-05 entry "the search is in vector mode, and the
  threshold has no default" in `docs/DECISIONS.md`.
