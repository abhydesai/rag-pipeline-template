"""The chat model over the LLM gateway, through the OpenAI SDK."""

from collections.abc import Sequence

from openai import OpenAI, OpenAIError
from openai.types.chat import ChatCompletionMessageParam

from rag_pipeline.pipeline_types import ChatMessage


class GatewayError(RuntimeError):
    """The LLM gateway could not be reached or gave a reply that cannot be used."""


class GatewayChatModel:
    """A ChatModel that sends one chat completion request to the gateway."""

    def __init__(self, client: OpenAI, model: str) -> None:
        # `client` carries the gateway's address, the caller's key and the time limit.
        # The SDK's own retries are turned off: a retry is the caller's choice, and
        # the gateway already retries a provider.
        self._client = client.with_options(max_retries=0)
        self._model = model

    def complete(self, messages: Sequence[ChatMessage]) -> str:
        """Send the messages and return the text of the first choice."""
        try:
            # These three fields and no other: the gateway refuses a request with a
            # field it does not support.
            completion = self._client.chat.completions.create(
                model=self._model,
                messages=[_as_sdk_message(message) for message in messages],
                temperature=0,
            )
        except (OpenAIError, ValueError) as error:
            # A timeout, a refused connection and a reply that is not a success are
            # all an `OpenAIError`. A body marked as JSON that is not JSON leaves the
            # SDK as a `JSONDecodeError`, which is a `ValueError`.
            raise GatewayError(
                f"The request to the gateway failed: {type(error).__name__}: {error}"
            ) from error
        try:
            content = completion.choices[0].message.content
        except (AttributeError, IndexError, KeyError, TypeError) as error:
            raise GatewayError("The gateway's reply holds no choice.") from error
        if not isinstance(content, str):
            raise GatewayError("The gateway's reply holds no text.")
        return content


def _as_sdk_message(message: ChatMessage) -> ChatCompletionMessageParam:
    # One branch per role, because the SDK has one message type per role.
    if message.role == "system":
        return {"role": "system", "content": message.content}
    if message.role == "user":
        return {"role": "user", "content": message.content}
    return {"role": "assistant", "content": message.content}
