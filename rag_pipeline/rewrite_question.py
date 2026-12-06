"""A follow-up question and the earlier turns into a question that stands on its own."""

from collections.abc import Sequence

from rag_pipeline.pipeline_types import ChatMessage, ChatModel, Prompts, Turn


def rewrite_question(
    question: str, history: Sequence[Turn], model: ChatModel, prompts: Prompts
) -> str:
    """Return the question as it is with no history, or rewritten with one model call."""
    if not history:
        return question
    turns = "\n".join(f"{turn.role}: {turn.text}" for turn in history)
    request = f"The conversation:\n{turns}\n\nThe last question:\n{question}"
    rewritten = model.complete(
        [
            ChatMessage("system", prompts.rewrite_instructions),
            ChatMessage("user", request),
        ]
    ).strip()
    # An empty rewrite would search for nothing, so the question is used as it is.
    return rewritten or question
