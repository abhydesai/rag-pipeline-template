"""Rule 18: the settings read from the environment, and the variable an error names."""

import json
from typing import Any

import httpx2
import pytest

from rag_pipeline.pipeline_settings import SettingsError, build_store, load_settings

ENVIRON = {
    "RAG_RETRIEVAL_URL": "http://retrieval.test",
    "RAG_COLLECTION": "guides",
    "RAG_GATEWAY_URL": "http://gateway.test",
    "RAG_GATEWAY_KEY": "made-up-gateway-key",
    "RAG_MODEL": "example-model",
    "RAG_MIN_SCORE": "0.42",
}


REQUIRED = sorted(set(ENVIRON) - {"RAG_MIN_SCORE"})


def test_the_settings_are_read_with_vector_mode_and_a_top_k_of_5_when_not_given() -> None:
    settings = load_settings(ENVIRON)

    assert (settings.collection, settings.min_score) == ("guides", 0.42)
    assert (settings.search_mode, settings.top_k) == ("vector", 5)


@pytest.mark.parametrize("without", [{}, {"RAG_MIN_SCORE": " "}], ids=["absent", "empty"])
def test_a_min_score_left_out_means_no_threshold(without: dict[str, str]) -> None:
    environ = {key: value for key, value in ENVIRON.items() if key != "RAG_MIN_SCORE"}

    assert load_settings({**environ, **without}).min_score is None


@pytest.mark.parametrize("mode", ["bm25", "hybrid"])
def test_a_min_score_with_a_mode_other_than_vector_is_refused(mode: str) -> None:
    with pytest.raises(SettingsError, match="RAG_MIN_SCORE"):
        load_settings({**ENVIRON, "RAG_SEARCH_MODE": mode})


@pytest.mark.parametrize("mode", ["vector", "bm25", "hybrid"])
def test_each_search_mode_is_read_when_no_min_score_is_given(mode: str) -> None:
    environ = {**ENVIRON, "RAG_MIN_SCORE": "", "RAG_SEARCH_MODE": mode}

    assert load_settings(environ).search_mode == mode


def test_a_search_mode_the_retrieval_service_does_not_have_is_named() -> None:
    with pytest.raises(SettingsError, match="RAG_SEARCH_MODE"):
        load_settings({**ENVIRON, "RAG_SEARCH_MODE": "Vector"})


def test_the_store_built_from_the_settings_searches_in_their_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[Any] = []
    real_client = httpx2.Client

    def answer(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(200, json={"results": []})

    def client_with_a_made_up_service(**arguments: Any) -> httpx2.Client:
        return real_client(**arguments, transport=httpx2.MockTransport(answer))

    monkeypatch.setattr(httpx2, "Client", client_with_a_made_up_service)
    environ = {**ENVIRON, "RAG_MIN_SCORE": "", "RAG_SEARCH_MODE": "hybrid"}

    build_store(load_settings(environ)).search("clause 5.2", k=3)

    (request,) = sent
    assert json.loads(request.content)["mode"] == "hybrid"


@pytest.mark.parametrize("name", REQUIRED)
def test_a_missing_or_empty_required_variable_is_named(name: str) -> None:
    without = {key: value for key, value in ENVIRON.items() if key != name}

    with pytest.raises(SettingsError, match=name):
        load_settings(without)
    with pytest.raises(SettingsError, match=name):
        load_settings({**ENVIRON, name: "  "})


@pytest.mark.parametrize("value", ["high", "nan", "inf"])
def test_a_min_score_that_is_not_a_finite_number_is_named(value: str) -> None:
    with pytest.raises(SettingsError, match="RAG_MIN_SCORE"):
        load_settings({**ENVIRON, "RAG_MIN_SCORE": value})


@pytest.mark.parametrize("top_k", ["0", "101", "-3", "2.5", "many"])
def test_a_top_k_outside_1_to_100_is_named(top_k: str) -> None:
    with pytest.raises(SettingsError, match="RAG_TOP_K"):
        load_settings({**ENVIRON, "RAG_TOP_K": top_k})


@pytest.mark.parametrize(("top_k", "read"), [("1", 1), ("100", 100)])
def test_a_top_k_at_either_end_of_the_range_is_accepted(top_k: str, read: int) -> None:
    assert load_settings({**ENVIRON, "RAG_TOP_K": top_k}).top_k == read
