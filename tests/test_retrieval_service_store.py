"""Rules 15 and 17: the store's requests to the retrieval service, and its errors."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest

from rag_pipeline.pipeline_types import Chunk
from rag_pipeline.retrieval_service_store import (
    RetrievalServiceError,
    RetrievalServiceStore,
    SearchMode,
)

Handler = Callable[[httpx2.Request], httpx2.Response]


def store_answered_by(handler: Handler) -> RetrievalServiceStore:
    http = httpx2.Client(
        base_url="http://retrieval.test", transport=httpx2.MockTransport(handler)
    )
    return RetrievalServiceStore(http, "handbook")


def recording(requests: list[httpx2.Request], status: int, body: Any) -> Handler:
    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(status, json=body)

    return handler


def a_chunk(index: int) -> Chunk:
    metadata = {"team": "ops", "document_id": "guide", "chunk_index": index}
    return Chunk(f"guide#{index:04d}", "guide", index, f"text {index}", metadata)


def test_an_upsert_sends_each_chunk_as_one_document_of_the_collection() -> None:
    requests: list[httpx2.Request] = []
    store = store_answered_by(recording(requests, 200, {"upserted": 2}))

    store.upsert([a_chunk(0), a_chunk(1)])

    (request,) = requests
    assert (request.method, request.url.path) == (
        "POST",
        "/collections/handbook/documents",
    )
    assert json.loads(request.content)["documents"][1] == {
        "id": "guide#0001",
        "text": "text 1",
        "metadata": {"team": "ops", "document_id": "guide", "chunk_index": 1},
    }


def test_a_delete_sends_the_documents_id_as_a_filter_and_returns_the_count() -> None:
    requests: list[httpx2.Request] = []
    store = store_answered_by(recording(requests, 200, {"deleted": 3}))

    assert store.delete("guide") == 3

    (request,) = requests
    assert request.url.path == "/collections/handbook/documents/delete"
    assert json.loads(request.content) == {"filter": {"document_id": "guide"}}


A_RESULT = {
    "id": "guide#0003",
    "score": 0.71,
    "text": "text 3",
    "metadata": {"team": "ops", "document_id": "guide", "chunk_index": 3},
}


@pytest.mark.parametrize("reply", [{}, {"upserted": 1}], ids=["no count", "one of two"])
def test_an_upsert_the_service_does_not_confirm_raises(reply: dict[str, int]) -> None:
    store = store_answered_by(recording([], 200, reply))

    with pytest.raises(RetrievalServiceError):
        store.upsert([a_chunk(0), a_chunk(1)])


def test_a_search_is_a_vector_search_with_metadata_no_filter_and_no_guards() -> None:
    requests: list[httpx2.Request] = []
    store = store_answered_by(recording(requests, 200, {"results": [A_RESULT]}))

    (found,) = store.search("how many days", k=5)

    (request,) = requests
    assert request.url.path == "/collections/handbook/search"
    assert json.loads(request.content) == {
        "query": "how many days",
        "mode": "vector",
        "k": 5,
        "include_metadata": True,
        "number_guard": "off",
        "name_guard": "off",
    }
    assert found.score == 0.71
    assert found.chunk == a_chunk(3)


@pytest.mark.parametrize("mode", ["bm25", "hybrid"])
def test_a_store_given_a_search_mode_sends_it_with_the_search(mode: SearchMode) -> None:
    requests: list[httpx2.Request] = []
    http = httpx2.Client(
        base_url="http://retrieval.test",
        transport=httpx2.MockTransport(recording(requests, 200, {"results": []})),
    )

    assert RetrievalServiceStore(http, "handbook", mode).search("clause 5.2", k=3) == []

    (request,) = requests
    assert json.loads(request.content)["mode"] == mode


def test_creating_the_collection_accepts_that_it_exists_already() -> None:
    requests: list[httpx2.Request] = []
    exists = {"error": {"code": "collection_exists", "message": "It exists."}}
    store = store_answered_by(recording(requests, 409, exists))

    store.create_collection_if_absent()

    (request,) = requests
    assert request.url.path == "/collections"
    assert json.loads(request.content) == {"name": "handbook"}


def test_creating_the_collection_fails_on_another_conflict() -> None:
    mismatch = {"error": {"code": "embedder_mismatch", "message": "Another model."}}
    store = store_answered_by(recording([], 409, mismatch))

    with pytest.raises(RetrievalServiceError):
        store.create_collection_if_absent()


def time_out(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ReadTimeout("too slow", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        recording([], 503, {"error": {"code": "store_unavailable", "message": "Down."}}),
        time_out,
        lambda request: httpx2.Response(200, text="not json"),
        recording([], 200, {"results": [{"id": "guide#0000", "score": 0.5}]}),
        recording([], 200, ["a list"]),
        recording([], 200, {"results": [{**A_RESULT, "text": None}]}),
        recording([], 200, {"results": [{**A_RESULT, "id": None}]}),
        recording([], 200, {"results": {}}),
    ],
    ids=[
        "not a success",
        "timeout",
        "not json",
        "result without text",
        "a list",
        "null text",
        "null id",
        "results not a list",
    ],
)
def test_a_reply_that_cannot_be_used_raises_and_no_result_is_returned(
    handler: Handler,
) -> None:
    store = store_answered_by(handler)

    with pytest.raises(RetrievalServiceError):
        store.search("how many days", k=5)
    with pytest.raises(RetrievalServiceError):
        store.delete("guide")
