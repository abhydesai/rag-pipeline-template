# Changelog

What changed in each version of the template, for someone who started from an earlier
one. Add an entry when a change is one a user of the template would notice.

A version is named by its date and is a git tag of the same name. A second version on
the same day adds a number, as in `2026-12-04.1`.

## Unreleased

- The data types, the chunker and indexing, replacing and deleting a document by its
  id.
- The chunk store over the retrieval service and the chat model over the LLM gateway.
- Rewriting a follow-up question and answering a question with citations or an
  abstention.
- The evaluation: retrieval scored apart from the answers, with a scorer that can be
  swapped. The commands are not built yet.
