"""Indexing, replacing and deleting a document by its id, and the chunk id scheme."""

from rag_pipeline.pipeline_types import (
    Chunk,
    Chunker,
    ChunkStore,
    ChunkText,
    Document,
)

# The retrieval service takes at most 1,000 documents in an upsert and 1,000 ids in a
# delete, so a document of at most 1,000 chunks is written and removed in one call each.
MAX_CHUNKS_PER_DOCUMENT = 1000

RESERVED_METADATA_KEYS = ("document_id", "chunk_index")


class DocumentRejected(ValueError):
    """A document that cannot be indexed, found before any call to the store."""


def chunk_id(document_id: str, index: int) -> str:
    """Give the id of a document's chunk at a position."""
    return f"{document_id}#{index:04d}"


def index_document(document: Document, chunker: Chunker, store: ChunkStore) -> int:
    """Write a document's chunks, replace an earlier version, and return their count."""
    _reject_bad_id_or_metadata(document)
    pieces = chunker(document.text)
    if not pieces:
        raise DocumentRejected(f"Document {document.id!r} gives no chunks.")
    if len(pieces) > MAX_CHUNKS_PER_DOCUMENT:
        raise DocumentRejected(
            f"Document {document.id!r} gives {len(pieces)} chunks, and the most a "
            f"document may have is {MAX_CHUNKS_PER_DOCUMENT}."
        )
    chunks = [_chunk_at(document, index, piece) for index, piece in enumerate(pieces)]
    # The upsert comes first: if it fails, the earlier version is still whole. If the
    # delete fails, indexing the document again repairs it.
    store.upsert(chunks)
    leftover_ids = _chunk_ids(document.id, start=len(chunks))
    if leftover_ids:
        store.delete(leftover_ids)
    return len(chunks)


def delete_document(document_id: str, store: ChunkStore) -> bool:
    """Remove every chunk of a document, and say whether any existed."""
    return store.delete(_chunk_ids(document_id, start=0)) > 0


def _reject_bad_id_or_metadata(document: Document) -> None:
    if not document.id:
        raise DocumentRejected("A document's id may not be empty.")
    if "#" in document.id:
        raise DocumentRejected(f"Document id {document.id!r} may not hold '#'.")
    for key in RESERVED_METADATA_KEYS:
        if key in document.metadata:
            raise DocumentRejected(
                f"Document {document.id!r} may not use the metadata key {key!r}."
            )


def _chunk_at(document: Document, index: int, piece: ChunkText) -> Chunk:
    # The two reserved keys come last, so a chunker's metadata cannot replace them.
    metadata = {
        **document.metadata,
        **piece.metadata,
        "document_id": document.id,
        "chunk_index": index,
    }
    return Chunk(
        id=chunk_id(document.id, index),
        document_id=document.id,
        index=index,
        text=piece.text,
        metadata=metadata,
    )


def _chunk_ids(document_id: str, start: int) -> list[str]:
    """Give the ids a document could have from a position up to the last one."""
    return [chunk_id(document_id, i) for i in range(start, MAX_CHUNKS_PER_DOCUMENT)]
