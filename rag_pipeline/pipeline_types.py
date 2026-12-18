"""The data types of the pipeline and the interfaces of its swap points."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, Protocol


@dataclass(frozen=True)
class Document:
    """One document to index, as the caller gives it."""

    id: str  # not empty, and holds no "#"
    text: str
    metadata: Mapping[str, str]  # may not use "document_id" or "chunk_index"


@dataclass(frozen=True)
class ChunkText:
    """A chunk's text and its own metadata, as a chunker gives it, before its id."""

    text: str
    metadata: Mapping[str, str]  # such as the section the text comes from


@dataclass(frozen=True)
class Chunk:
    """One piece of a document, as the store keeps it."""

    id: str  # f"{document_id}#{index:04d}"
    document_id: str
    index: int
    text: str
    metadata: Mapping[str, str | int]


@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk a search returned, with the store's score for it."""

    chunk: Chunk
    score: float


@dataclass(frozen=True)
class Turn:
    """One earlier turn of the conversation, sent by the caller."""

    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class ChatMessage:
    """One message of a request to the chat model."""

    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Citation:
    """A marker in the answer's text and the passage it points at."""

    marker: int  # the n of "[n]" in the answer's text
    source: RetrievedChunk


class Abstention(StrEnum):
    """The place where the pipeline declined to answer."""

    NO_PASSAGE_ABOVE_THRESHOLD = "no_passage_above_threshold"
    ANSWER_NOT_IN_PASSAGES = "answer_not_in_passages"
    NO_VALID_CITATION = "no_valid_citation"


@dataclass(frozen=True)
class Answer:
    """What one question gave: an answer with citations, or an abstention."""

    question: str
    standalone_question: str
    retrieved: tuple[RetrievedChunk, ...]  # the top k, as the store returned them
    # Those with a score of at least min_score, or all of them with no threshold.
    passages: tuple[RetrievedChunk, ...]
    text: str | None  # None when the pipeline abstained
    citations: tuple[Citation, ...]
    abstention: Abstention | None


@dataclass(frozen=True)
class Prompts:
    """The instructions the two model calls send."""

    rewrite_instructions: str
    answer_instructions: str


class Chunker(Protocol):
    """Swap point: splits a document's text into chunk texts, in order."""

    def __call__(self, text: str) -> list[ChunkText]: ...


class ChunkStore(Protocol):
    """Swap point: keeps chunks and searches them."""

    def upsert(self, chunks: Sequence[Chunk]) -> None:
        """Write the chunks, each replacing a chunk of the same id."""
        ...

    def delete(self, document_id: str) -> int:
        """Remove every chunk of the document, and return how many there were."""
        ...

    def search(self, query: str, k: int) -> list[RetrievedChunk]:
        """Return the k chunks that fit the query best, the best first."""
        ...


class ChatModel(Protocol):
    """Swap point: completes a list of chat messages with one reply."""

    def complete(self, messages: Sequence[ChatMessage]) -> str: ...


@dataclass(frozen=True)
class Pipeline:
    """The parts and the settings that answering a question uses."""

    store: ChunkStore
    model: ChatModel
    prompts: Prompts
    top_k: int
    min_score: float | None  # None means no threshold
