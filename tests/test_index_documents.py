"""Rules 2 to 7: chunk ids, rejected documents, replacing and deleting a document."""

from collections.abc import Sequence

import pytest

from rag_pipeline.index_documents import (
    DocumentRejected,
    delete_document,
    index_document,
)
from rag_pipeline.pipeline_types import Chunk, ChunkText, Document
from tests.in_memory_chunk_store import InMemoryChunkStore


def split_at_bars(text: str) -> list[ChunkText]:
    return [ChunkText(piece, {}) for piece in text.split("|") if piece]


def document(doc_id: str, text: str, **metadata: str) -> Document:
    return Document(id=doc_id, text=text, metadata=metadata)


def test_chunks_get_ids_by_position_and_metadata_of_their_document() -> None:
    store = InMemoryChunkStore()

    count = index_document(document("guide", "a|b|c", team="ops"), split_at_bars, store)

    assert count == 3
    assert list(store.chunks) == ["guide#0000", "guide#0001", "guide#0002"]
    second = store.chunks["guide#0001"]
    assert (second.document_id, second.index, second.text) == ("guide", 1, "b")
    assert second.metadata == {"team": "ops", "document_id": "guide", "chunk_index": 1}


def test_a_chunkers_metadata_is_kept_and_cannot_replace_the_reserved_keys() -> None:
    store = InMemoryChunkStore()

    def chunker(text: str) -> list[ChunkText]:
        return [ChunkText(text, {"section_number": "5.2", "document_id": "other"})]

    index_document(document("guide", "a", team="ops"), chunker, store)

    assert store.chunks["guide#0000"].metadata == {
        "team": "ops",
        "section_number": "5.2",
        "document_id": "guide",
        "chunk_index": 0,
    }


@pytest.mark.parametrize(
    "rejected",
    [
        document("", "a|b"),
        document("guide#1", "a|b"),
        document("guide", "a|b", document_id="other"),
        document("guide", "a|b", chunk_index="7"),
        document("guide", ""),
        document("guide", "x|" * 1001),
    ],
    ids=["empty id", "# in id", "document_id key", "chunk_index key", "none", "1001"],
)
def test_a_bad_document_is_rejected_before_any_call_to_the_store(
    rejected: Document,
) -> None:
    store = InMemoryChunkStore()

    with pytest.raises(DocumentRejected):
        index_document(rejected, split_at_bars, store)

    assert store.calls == []


def test_a_document_of_exactly_1000_chunks_is_indexed() -> None:
    store = InMemoryChunkStore()

    assert index_document(document("guide", "x|" * 1000), split_at_bars, store) == 1000
    assert "guide#0999" in store.chunks


def test_indexing_again_with_fewer_chunks_leaves_only_the_new_chunks() -> None:
    store = InMemoryChunkStore()
    index_document(document("other", "p|q|r"), split_at_bars, store)
    other_before = dict(store.chunks)
    index_document(document("guide", "a|b|c|d"), split_at_bars, store)

    index_document(document("guide", "new a|new b"), split_at_bars, store)

    of_guide = {i: c.text for i, c in store.chunks.items() if c.document_id == "guide"}
    assert of_guide == {"guide#0000": "new a", "guide#0001": "new b"}
    of_other = {i: c for i, c in store.chunks.items() if c.document_id == "other"}
    assert of_other == other_before


def test_indexing_again_deletes_the_earlier_version_before_the_upsert() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b|c"), split_at_bars, store)
    store.calls.clear()

    index_document(document("guide", "new a"), split_at_bars, store)

    assert store.calls == ["delete", "upsert"]


def test_a_failed_delete_sends_no_upsert_and_leaves_the_earlier_version_whole() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b|c"), split_at_bars, store)
    earlier = dict(store.chunks)
    store.calls.clear()

    def delete_that_fails(document_id: str) -> int:
        raise RuntimeError("the store is down")

    store.delete = delete_that_fails

    with pytest.raises(RuntimeError):
        index_document(document("guide", "new a"), split_at_bars, store)

    assert store.calls == []
    assert store.chunks == earlier


def test_indexing_the_same_document_twice_leaves_the_store_the_same() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b|c"), split_at_bars, store)
    after_first = dict(store.chunks)

    index_document(document("guide", "a|b|c"), split_at_bars, store)

    assert store.chunks == after_first


def test_a_failed_upsert_leaves_the_document_missing_until_it_is_indexed_again() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b|c"), split_at_bars, store)
    upsert_that_works = store.upsert

    def upsert_that_fails(chunks: Sequence[Chunk]) -> None:
        raise RuntimeError("the store is down")

    store.upsert = upsert_that_fails
    with pytest.raises(RuntimeError):
        index_document(document("guide", "new a"), split_at_bars, store)
    assert store.chunks == {}
    store.upsert = upsert_that_works

    index_document(document("guide", "new a"), split_at_bars, store)

    assert {i: c.text for i, c in store.chunks.items()} == {"guide#0000": "new a"}


def test_deleting_a_document_removes_its_chunks_and_no_other() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b|c"), split_at_bars, store)
    index_document(document("guide-2", "p|q"), split_at_bars, store)

    assert delete_document("guide", store) is True

    assert list(store.chunks) == ["guide-2#0000", "guide-2#0001"]


def test_deleting_a_document_the_store_does_not_hold_returns_false() -> None:
    store = InMemoryChunkStore()
    index_document(document("guide", "a|b"), split_at_bars, store)

    assert delete_document("absent", store) is False
    assert len(store.chunks) == 2
