"""The chunk store over the retrieval service's HTTP interface."""

from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal

import httpx2

from rag_pipeline.pipeline_types import Chunk, RetrievedChunk

# The retrieval service's ways of searching: by meaning, by words, or both fused.
SearchMode = Literal["vector", "bm25", "hybrid"]


class RetrievalServiceError(RuntimeError):
    """The retrieval service could not be reached or gave a reply that cannot be used."""


class RetrievalServiceStore:
    """A ChunkStore that keeps each chunk as one document of a collection."""

    def __init__(
        self, http: httpx2.Client, collection: str, search_mode: SearchMode = "vector"
    ) -> None:
        # `http` carries the service's address as its base URL, and the time limit.
        self._http = http
        self._collection = collection
        self._search_mode = search_mode

    def create_collection_if_absent(self) -> None:
        """Create the collection, and accept that it exists already."""
        reply = self._send("/collections", {"name": self._collection})
        if reply.status_code == 409 and _error_code(reply) == "collection_exists":
            return
        _raise_unless_success(reply)

    def upsert(self, chunks: Sequence[Chunk]) -> None:
        """Write the chunks in one request, which the service takes whole or not."""
        # `delete` filters on the `document_id` in a chunk's metadata, which
        # `index_document` sets on every chunk it builds.
        documents = [
            {"id": chunk.id, "text": chunk.text, "metadata": dict(chunk.metadata)}
            for chunk in chunks
        ]
        body = self._post("documents", {"documents": documents})
        # Without the service's count, the write is not known to have happened, and
        # the caller would report as indexed a document whose chunks were deleted.
        if _read(body, lambda: body["upserted"]) != len(documents):
            raise RetrievalServiceError(
                f"The service did not confirm {len(documents)} chunks: {str(body)[:200]}"
            )

    def delete(self, document_id: str) -> int:
        """Remove every chunk of the document, and return how many there were."""
        # A delete by a filter is one transaction in the service, with no limit on
        # the number of chunks.
        by_document = {"filter": {"document_id": document_id}}
        body = self._post("documents/delete", by_document)
        return _read(body, lambda: int(body["deleted"]))

    def search(self, query: str, k: int) -> list[RetrievedChunk]:
        """Return the k chunks that fit the query best in the store's search mode."""
        # Only a vector score is a similarity that a threshold can be set on. A hybrid
        # score is a sum over ranks, and a BM25 score has no fixed scale.
        # The service's guards are off: they drop a result whose numbers or names differ
        # from the query's, which suits a product search but drops the passage that
        # answers "Does the limit rise to 25?" because it says 23.
        search = {
            "query": query,
            "mode": self._search_mode,
            "k": k,
            "include_metadata": True,
            "number_guard": "off",
            "name_guard": "off",
        }
        body = self._post("search", search)
        return _read(body, lambda: [_retrieved_chunk(one) for one in _list(body)])

    def _post(self, path: str, json: Mapping[str, Any]) -> Any:
        reply = self._send(f"/collections/{self._collection}/{path}", json)
        _raise_unless_success(reply)
        try:
            return reply.json()
        except ValueError as error:
            raise RetrievalServiceError("The reply is not JSON.") from error

    def _send(self, path: str, json: Mapping[str, Any]) -> httpx2.Response:
        try:
            return self._http.post(path, json=json)
        except httpx2.HTTPError as error:
            # A timeout and a refused connection are both an `HTTPError`.
            raise RetrievalServiceError(
                f"The request to {path} failed: {type(error).__name__}."
            ) from error


def _raise_unless_success(reply: httpx2.Response) -> None:
    if not reply.is_success:
        raise RetrievalServiceError(
            f"The retrieval service answered {reply.status_code}: {reply.text[:200]}"
        )


def _error_code(reply: httpx2.Response) -> str | None:
    try:
        return reply.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


def _read[T](body: Any, read: Callable[[], T]) -> T:
    """Read a value from a reply's body, or say that the body has another shape."""
    try:
        return read()
    except (KeyError, TypeError, ValueError) as error:
        raise RetrievalServiceError(
            f"The reply has another shape than expected: {str(body)[:200]}"
        ) from error


def _list(body: Any) -> list[Any]:
    # A mapping in place of the list would be iterated as no results, and the
    # pipeline would abstain where the service has failed.
    results = body["results"]
    if not isinstance(results, list):
        raise TypeError(f"Expected a list and got {type(results).__name__}.")
    return results


def _retrieved_chunk(result: Mapping[str, Any]) -> RetrievedChunk:
    metadata = result["metadata"]
    chunk = Chunk(
        id=_text(result["id"]),
        document_id=_text(metadata["document_id"]),
        index=int(metadata["chunk_index"]),
        text=_text(result["text"]),
        metadata=metadata,
    )
    return RetrievedChunk(chunk, float(result["score"]))


def _text(value: object) -> str:
    # `str(None)` would give a chunk whose text is "None", which could then be cited.
    if not isinstance(value, str):
        raise TypeError(f"Expected text and got {type(value).__name__}.")
    return value
