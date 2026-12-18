"""The path of one question: rewrite, retrieve, threshold, generate, check."""

import re
from collections.abc import Sequence

from rag_pipeline.pipeline_types import (
    Abstention,
    Answer,
    ChatMessage,
    Citation,
    Pipeline,
    RetrievedChunk,
    Turn,
)
from rag_pipeline.prompts import NOT_IN_PASSAGES
from rag_pipeline.rewrite_question import rewrite_question

# A citation marker, with the white space before it, so that removing a marker does
# not leave a gap in the sentence.
_MARKER = re.compile(r"\s*\[(-?\d+)\]")


def answer_question(question: str, history: Sequence[Turn], pipeline: Pipeline) -> Answer:
    """Answer a question from the indexed documents with citations, or abstain."""
    standalone = rewrite_question(question, history, pipeline.model, pipeline.prompts)
    retrieved = tuple(pipeline.store.search(standalone, pipeline.top_k))
    min_score = pipeline.min_score
    passages = tuple(
        found for found in retrieved if min_score is None or found.score >= min_score
    )

    def result(
        text: str | None, citations: tuple[Citation, ...], abstention: Abstention | None
    ) -> Answer:
        return Answer(
            question, standalone, retrieved, passages, text, citations, abstention
        )

    if not passages:
        return result(None, (), Abstention.NO_PASSAGE_ABOVE_THRESHOLD)
    # The earlier turns are not sent, so an earlier answer cannot act as a source.
    reply = pipeline.model.complete(
        [
            ChatMessage("system", pipeline.prompts.answer_instructions),
            ChatMessage("user", _passages_and_question(passages, standalone)),
        ]
    )
    if NOT_IN_PASSAGES in reply:
        return result(None, (), Abstention.ANSWER_NOT_IN_PASSAGES)
    text, citations = _check_citations(reply, passages)
    if not citations:
        return result(None, (), Abstention.NO_VALID_CITATION)
    return result(text, citations, None)


def _passages_and_question(passages: Sequence[RetrievedChunk], question: str) -> str:
    numbered = "\n\n".join(
        f"[{number}] {passage.chunk.text}" for number, passage in enumerate(passages, 1)
    )
    return f"Passages:\n\n{numbered}\n\nQuestion: {question}"


def _check_citations(
    reply: str, passages: Sequence[RetrievedChunk]
) -> tuple[str, tuple[Citation, ...]]:
    """Remove each marker that points at no passage, and build a citation per number."""
    used: set[int] = set()

    def keep_or_remove(marker: re.Match[str]) -> str:
        number = int(marker.group(1))
        if 1 <= number <= len(passages):
            used.add(number)
            return marker.group(0)
        return ""

    text = _MARKER.sub(keep_or_remove, reply).strip()
    citations = tuple(Citation(n, passages[n - 1]) for n in sorted(used))
    return text, citations
