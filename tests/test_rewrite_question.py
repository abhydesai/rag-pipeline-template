"""Rule 13: when a question is rewritten, and what the rewrite falls back to."""

from rag_pipeline.pipeline_types import Turn
from rag_pipeline.prompts import DEFAULT_PROMPTS
from rag_pipeline.rewrite_question import rewrite_question
from tests.scripted_chat_model import ScriptedChatModel

HISTORY = [
    Turn("user", "How long is the warranty on the pump?"),
    Turn("assistant", "Two years [1]."),
]


def test_with_no_history_the_question_is_returned_and_the_model_is_not_called() -> None:
    model = ScriptedChatModel()

    rewritten = rewrite_question("How long is it?", [], model, DEFAULT_PROMPTS)

    assert rewritten == "How long is it?"
    assert model.requests == []


def test_with_a_history_one_call_holds_the_instructions_the_turns_and_the_question() -> (
    None
):
    model = ScriptedChatModel(" How long is the warranty on the filter?\n")

    rewritten = rewrite_question("And on the filter?", HISTORY, model, DEFAULT_PROMPTS)

    assert rewritten == "How long is the warranty on the filter?"
    (request,) = model.requests
    assert request[0].content == DEFAULT_PROMPTS.rewrite_instructions
    sent = request[-1].content
    assert "How long is the warranty on the pump?" in sent
    assert "Two years [1]." in sent
    assert "And on the filter?" in sent


def test_an_empty_rewrite_falls_back_to_the_question() -> None:
    model = ScriptedChatModel("  \n")

    rewritten = rewrite_question("And on the filter?", HISTORY, model, DEFAULT_PROMPTS)

    assert rewritten == "And on the filter?"
