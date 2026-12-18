"""A chunk store kept in memory for the tests, with the retrieval service's limit."""

from collections.abc import Sequence

from rag_pipeline.pipeline_types import Chunk, RetrievedChunk

MAX_ITEMS_PER_CALL = 1000


class InMemoryChunkStore:
    """A ChunkStore that scores a chunk by the share of the query's words it holds."""

    def __init__(self) -> None:
        self.chunks: dict[str, Chunk] = {}
        self.calls: list[str] = []

    def upsert(self, chunks: Sequence[Chunk]) -> None:
        assert len(chunks) <= MAX_ITEMS_PER_CALL
        self.calls.append("upsert")
        self.chunks.update({chunk.id: chunk for chunk in chunks})

    def delete(self, document_id: str) -> int:
        self.calls.append("delete")
        held = [
            chunk_id
            for chunk_id, chunk in self.chunks.items()
            if chunk.document_id == document_id
        ]
        for chunk_id in held:
            del self.chunks[chunk_id]
        return len(held)

    def search(self, query: str, k: int) -> list[RetrievedChunk]:
        self.calls.append("search")
        words = set(query.lower().split())
        scored = [
            RetrievedChunk(chunk, _share_of_words_held(words, chunk.text))
            for chunk in self.chunks.values()
        ]
        return sorted(scored, key=lambda found: found.score, reverse=True)[:k]


def _share_of_words_held(words: set[str], text: str) -> float:
    if not words:
        return 0.0
    return len(words & set(text.lower().split())) / len(words)
