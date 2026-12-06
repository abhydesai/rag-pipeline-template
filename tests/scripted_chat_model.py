"""A chat model for the tests that answers from a script and records its requests."""

from collections.abc import Sequence

from rag_pipeline.pipeline_types import ChatMessage


class ScriptedChatModel:
    """A ChatModel that gives its replies in order, one per call."""

    def __init__(self, *replies: str) -> None:
        self._replies = list(replies)
        self.requests: list[Sequence[ChatMessage]] = []

    def complete(self, messages: Sequence[ChatMessage]) -> str:
        self.requests.append(messages)
        assert self._replies, "The model was called more often than the script allows."
        return self._replies.pop(0)
