# Replace a document through the delete by filter

Status: planned, waiting on the retrieval service

## What and why

A replace is one upsert and then one delete of a fixed range of ids. Between the two
requests, and after a delete that fails, a search finds the new chunks and what is
left of the earlier version together. The range also caps a document at 1,000 chunks.

The user agreed on 2026-12-17 that a replace deletes the document's chunks by a
filter and then upserts the new ones. This replaces the 2026-12-05 entry "the chunks
of an earlier version are removed by deleting a fixed range of ids" in
`docs/DECISIONS.md`, and with it the rule that the upsert comes first.

The build waits on the retrieval service: its delete by a metadata filter is planned
there and not built.

## Spec

- `index_document` rejects a document before any call to the store, as now. It then
  sends one delete with the filter `{"document_id": <the document's id>}`, and then
  the upsert of every chunk.
- A search never finds chunks of two versions of a document together. Between the
  delete and the upsert the document is missing. If the upsert fails it stays missing,
  and running `index_document` again repairs it.
- `delete_document` sends the same delete and returns whether any chunk existed.
- `ChunkStore.delete` takes a document's id in place of a list of chunk ids, and
  returns the number of chunks deleted.
- The cap of 1,000 chunks goes. The retrieval service takes at most 1,000 documents in
  one upsert, so a longer document is written in several upserts. A chunk's position
  stays four digits, so a document has at most 10,000 chunks, and a longer one is
  rejected with `DocumentRejected`.
- Chunk ids and the metadata keys `document_id` and `chunk_index` stay as they are.

## Plan

- [ ] 1. `ChunkStore` in `pipeline_types.py`, `retrieval_service_store.py` and
      `index_documents.py`: the delete by a document's id, the order of the two
      requests, and the upsert in parts. Proof: tests that a replace with fewer chunks
      leaves no chunk of the earlier version, that the delete is sent before the
      upsert, and that a document of more than 1,000 chunks is written whole.
- [ ] 2. By hand against a running retrieval service that has the delete by filter:
      the handbook example's steps that replace and delete a chapter.
- [ ] 3. `docs/SPEC.md`, `docs/spec/pipeline.md` and the README say the new path, its
      rules and its limit, and the "At scale" row on a second writer is brought in
      line. An entry in `docs/DECISIONS.md` and one in `CHANGELOG.md`. Then this file
      is deleted with its row in the README's file table.

## Open questions

None.

## Notes for the next session

Nothing is built yet. Step 1 can be built against a store written in the tests. Step
2 needs a version of the retrieval service with the delete by filter.
