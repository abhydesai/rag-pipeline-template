"""Rules 8 to 12, 14 and 24: the path of one question and where it abstains."""

from collections.abc import Sequence
from pathlib import Path

import pytest

import rag_pipeline
from rag_pipeline.answer_question import answer_question
from rag_pipeline.index_documents import delete_document, index_document
from rag_pipeline.pipeline_types import (
    Abstention,
    Answer,
    Chunk,
    ChunkStore,
    ChunkText,
    Document,
    Pipeline,
    RetrievedChunk,
    Turn,
)
from rag_pipeline.prompts import DEFAULT_PROMPTS
from tests.in_memory_chunk_store import InMemoryChunkStore
from tests.scripted_chat_model import ScriptedChatModel


class StoreWithFixedResults:
    """A ChunkStore whose search gives the same scored chunks for every query."""

    def __init__(self, *scored_texts: tuple[str, float]) -> None:
        self.queries: list[str] = []
        self._results = [
            RetrievedChunk(Chunk(f"doc#{i:04d}", "doc", i, text, {}), score)
            for i, (text, score) in enumerate(scored_texts)
        ]

    def upsert(self, chunks: Sequence[Chunk]) -> None:
        raise NotImplementedError

    def delete(self, document_id: str) -> int:
        raise NotImplementedError

    def search(self, query: str, k: int) -> list[RetrievedChunk]:
        self.queries.append(query)
        return self._results[:k]


def pipeline_of(
    store: ChunkStore, model: ScriptedChatModel, min_score: float | None
) -> Pipeline:
    return Pipeline(store, model, DEFAULT_PROMPTS, top_k=5, min_score=min_score)


def test_with_no_chunk_at_the_threshold_it_abstains_without_an_answer_call() -> None:
    store = StoreWithFixedResults(("The pump runs on mains power.", 0.49))
    model = ScriptedChatModel()

    answer = answer_question("How loud is it?", [], pipeline_of(store, model, 0.5))

    assert answer.abstention is Abstention.NO_PASSAGE_ABOVE_THRESHOLD
    assert (answer.text, answer.citations, answer.passages) == (None, (), ())
    assert len(answer.retrieved) == 1
    assert model.requests == []


def test_a_score_equal_to_the_threshold_clears_it() -> None:
    store = StoreWithFixedResults(("The warranty is two years.", 0.5))
    model = ScriptedChatModel("Two years [1].")

    answer = answer_question("How long?", [], pipeline_of(store, model, 0.5))

    assert answer.abstention is None
    assert len(answer.passages) == 1


def test_with_no_threshold_every_retrieved_chunk_reaches_the_answer_call() -> None:
    store = StoreWithFixedResults(
        ("The filter's warranty is one year.", 0.02),
        ("The pump is blue.", -0.3),
    )
    model = ScriptedChatModel("One year [1].")

    answer = answer_question("How long?", [], pipeline_of(store, model, None))

    assert answer.passages == answer.retrieved
    (request,) = model.requests
    assert "[1] The filter's warranty is one year." in request[1].content
    assert "[2] The pump is blue." in request[1].content
    assert answer.abstention is None


def test_with_no_threshold_and_no_chunk_retrieved_it_abstains_without_a_call() -> None:
    model = ScriptedChatModel()

    answer = answer_question(
        "How long?", [], pipeline_of(StoreWithFixedResults(), model, None)
    )

    assert answer.abstention is Abstention.NO_PASSAGE_ABOVE_THRESHOLD
    assert model.requests == []


def test_the_answer_call_holds_the_passages_and_the_standalone_question_only() -> None:
    store = StoreWithFixedResults(
        ("The filter's warranty is one year.", 0.8),
        ("The pump is blue.", 0.2),
    )
    model = ScriptedChatModel("How long is the filter's warranty?", "One year [1].")
    history = [
        Turn("user", "How long is the warranty on the pump?"),
        Turn("assistant", "Two years [1]."),
    ]

    answer = answer_question("And the filter?", history, pipeline_of(store, model, 0.5))

    assert store.queries == ["How long is the filter's warranty?"]
    assert answer.standalone_question == "How long is the filter's warranty?"
    instructions, request = model.requests[1]
    assert instructions.content == DEFAULT_PROMPTS.answer_instructions
    assert "[1] The filter's warranty is one year." in request.content
    assert "How long is the filter's warranty?" in request.content
    assert "The pump is blue." not in request.content
    assert "Two years" not in request.content
    assert "And the filter?" not in request.content


def test_a_reply_that_says_not_in_passages_gives_that_abstention() -> None:
    store = StoreWithFixedResults(("The warranty is two years.", 0.9))
    model = ScriptedChatModel("NOT_IN_PASSAGES")

    answer = answer_question("Who signs it?", [], pipeline_of(store, model, 0.5))

    assert answer.abstention is Abstention.ANSWER_NOT_IN_PASSAGES
    assert (answer.text, answer.citations) == (None, ())


def test_a_number_that_matches_no_passage_is_removed_from_the_text() -> None:
    store = StoreWithFixedResults(
        ("The warranty is two years.", 0.9), ("It covers the motor.", 0.8)
    )
    model = ScriptedChatModel("Two years [2] [7] [-1], for the motor [0][2].")

    answer = answer_question("How long?", [], pipeline_of(store, model, 0.5))

    assert answer.text == "Two years [2], for the motor[2]."
    (citation,) = answer.citations
    assert citation.marker == 2
    assert citation.source.chunk.text == "It covers the motor."
    assert answer.abstention is None


def test_each_number_used_gives_one_citation_of_its_passage_in_number_order() -> None:
    store = StoreWithFixedResults(
        ("The warranty is two years.", 0.9), ("It covers the motor.", 0.8)
    )
    model = ScriptedChatModel("It covers the motor [2] for two years [1][2].")

    answer = answer_question("How long?", [], pipeline_of(store, model, 0.5))

    assert [(c.marker, c.source.chunk.text) for c in answer.citations] == [
        (1, "The warranty is two years."),
        (2, "It covers the motor."),
    ]


@pytest.mark.parametrize("reply", ["Two years.", "Two years [3]."])
def test_a_reply_with_no_valid_number_gives_no_valid_citation(reply: str) -> None:
    store = StoreWithFixedResults(("The warranty is two years.", 0.9))
    model = ScriptedChatModel(reply)

    answer = answer_question("How long?", [], pipeline_of(store, model, 0.5))

    assert answer.abstention is Abstention.NO_VALID_CITATION
    assert (answer.text, answer.citations) == (None, ())


def test_an_answer_follows_a_document_as_it_is_replaced_and_then_deleted() -> None:
    store = InMemoryChunkStore()
    question = "how long is the pump warranty"

    def one_chunk(text: str) -> list[ChunkText]:
        return [ChunkText(text, {})]

    def ask(reply: str | None) -> Answer:
        model = ScriptedChatModel(*([reply] if reply else []))
        return answer_question(question, [], pipeline_of(store, model, 0.5))

    first = Document("warranty", "the pump warranty is two years long", {})
    index_document(first, one_chunk, store)
    answer = ask("Two years [1].")
    assert answer.citations[0].source.chunk.text == first.text

    second = Document("warranty", "the pump warranty is now three years long", {})
    index_document(second, one_chunk, store)
    answer = ask("Three years [1].")
    assert [found.chunk.text for found in answer.retrieved] == [second.text]
    assert answer.citations[0].source.chunk.text == second.text

    delete_document("warranty", store)
    answer = ask(None)
    assert answer.abstention is Abstention.NO_PASSAGE_ABOVE_THRESHOLD


def test_no_module_of_the_package_holds_a_word_of_the_example() -> None:
    package = Path(rag_pipeline.__file__).parent

    for module in package.glob("*.py"):
        text = module.read_text().lower()
        for word in ("handbook", "employee", "vacation"):
            assert word not in text, f"{module.name} holds {word!r}"
