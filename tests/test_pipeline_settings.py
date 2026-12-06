"""Rule 18: the settings read from the environment, and the variable an error names."""

import pytest

from rag_pipeline.pipeline_settings import SettingsError, load_settings

ENVIRON = {
    "RAG_RETRIEVAL_URL": "http://retrieval.test",
    "RAG_COLLECTION": "guides",
    "RAG_GATEWAY_URL": "http://gateway.test",
    "RAG_GATEWAY_KEY": "made-up-gateway-key",
    "RAG_MODEL": "example-model",
    "RAG_MIN_SCORE": "0.42",
}


def test_the_settings_are_read_and_top_k_is_5_when_not_given() -> None:
    settings = load_settings(ENVIRON)

    assert (settings.collection, settings.min_score, settings.top_k) == (
        "guides",
        0.42,
        5,
    )


@pytest.mark.parametrize("name", sorted(ENVIRON))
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
