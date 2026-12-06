"""The settings read from the environment, and the pipeline built from them."""

import math
from collections.abc import Mapping
from dataclasses import dataclass

import httpx2
from openai import OpenAI

from rag_pipeline.gateway_chat_model import GatewayChatModel
from rag_pipeline.pipeline_types import Pipeline
from rag_pipeline.prompts import DEFAULT_PROMPTS
from rag_pipeline.retrieval_service_store import RetrievalServiceStore

DEFAULT_TOP_K = 5
# The retrieval service returns at most 100 results for a search.
MAX_TOP_K = 100

# Seconds. An upsert of a long document waits on the service's embedding model, and
# an answer waits on a language model.
RETRIEVAL_TIMEOUT = 60.0
GATEWAY_TIMEOUT = 120.0


@dataclass(frozen=True)
class Settings:
    """What the pipeline reads from the environment."""

    retrieval_url: str
    collection: str
    gateway_url: str
    gateway_key: str
    model: str
    min_score: float  # required, with no default
    top_k: int  # 1 to 100, and 5 when not given


class SettingsError(ValueError):
    """A variable of the environment that is missing or holds a value of no use."""


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Read the settings, and name the variable that is missing or wrong."""

    def required(name: str) -> str:
        value = environ.get(name, "").strip()
        if not value:
            raise SettingsError(f"{name} is not set.")
        return value

    return Settings(
        retrieval_url=required("RAG_RETRIEVAL_URL"),
        collection=required("RAG_COLLECTION"),
        gateway_url=required("RAG_GATEWAY_URL"),
        gateway_key=required("RAG_GATEWAY_KEY"),
        model=required("RAG_MODEL"),
        min_score=_min_score(required("RAG_MIN_SCORE")),
        top_k=_top_k(environ.get("RAG_TOP_K", "").strip()),
    )


def _min_score(value: str) -> float:
    try:
        min_score = float(value)
    except ValueError:
        raise SettingsError("RAG_MIN_SCORE is not a number.") from None
    # float() takes "nan", and no score is at or above NaN, so every question abstains.
    if not math.isfinite(min_score):
        raise SettingsError("RAG_MIN_SCORE is not a finite number.")
    return min_score


def _top_k(value: str) -> int:
    if not value:
        return DEFAULT_TOP_K
    if not value.isdecimal() or not 1 <= int(value) <= MAX_TOP_K:
        raise SettingsError(f"RAG_TOP_K is not a whole number from 1 to {MAX_TOP_K}.")
    return int(value)


def build_store(settings: Settings) -> RetrievalServiceStore:
    """Build the chunk store over the retrieval service the settings name."""
    http = httpx2.Client(base_url=settings.retrieval_url, timeout=RETRIEVAL_TIMEOUT)
    return RetrievalServiceStore(http, settings.collection)


def build_pipeline(settings: Settings) -> Pipeline:
    """Build the pipeline over the two services the settings name."""
    client = OpenAI(
        base_url=f"{settings.gateway_url.rstrip('/')}/v1",
        api_key=settings.gateway_key,
        timeout=GATEWAY_TIMEOUT,
    )
    return Pipeline(
        store=build_store(settings),
        model=GatewayChatModel(client, settings.model),
        prompts=DEFAULT_PROMPTS,
        top_k=settings.top_k,
        min_score=settings.min_score,
    )
