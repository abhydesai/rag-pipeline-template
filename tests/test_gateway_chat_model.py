"""Rules 15 and 16: the request to the LLM gateway, and its errors."""

import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from openai import OpenAI

from rag_pipeline.gateway_chat_model import GatewayChatModel, GatewayError
from rag_pipeline.pipeline_types import ChatMessage

Handler = Callable[[httpx2.Request], httpx2.Response]

MESSAGES = [
    ChatMessage("system", "Answer from the passages."),
    ChatMessage("user", "How many days?"),
]


def model_answered_by(handler: Handler) -> GatewayChatModel:
    client = OpenAI(
        base_url="http://gateway.test/v1",
        api_key="made-up-gateway-key",
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    return GatewayChatModel(client, "example-model")


def completion(message: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": "made-up",
        "object": "chat.completion",
        "created": 0,
        "model": "example-model",
        "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
    }


def test_the_request_holds_model_messages_and_temperature_and_no_other_field() -> None:
    requests: list[httpx2.Request] = []

    def gateway(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        reply = completion({"role": "assistant", "content": "Twenty days [1]."})
        return httpx2.Response(200, json=reply)

    reply = model_answered_by(gateway).complete(MESSAGES)

    assert reply == "Twenty days [1]."
    (request,) = requests
    assert request.url.path == "/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer made-up-gateway-key"
    assert json.loads(request.content) == {
        "model": "example-model",
        "messages": [
            {"role": "system", "content": "Answer from the passages."},
            {"role": "user", "content": "How many days?"},
        ],
        "temperature": 0,
    }


def test_a_failed_request_is_not_sent_again() -> None:
    requests: list[httpx2.Request] = []

    def gateway(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(503, json={"error": {"message": "No provider."}})

    with pytest.raises(GatewayError):
        model_answered_by(gateway).complete(MESSAGES)

    assert len(requests) == 1


def time_out(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ReadTimeout("too slow", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        lambda request: httpx2.Response(401, json={"error": {"message": "No key."}}),
        time_out,
        lambda request: httpx2.Response(200, text="not json"),
        lambda request: httpx2.Response(200, json={"id": "made-up", "choices": []}),
        lambda request: httpx2.Response(
            200, json=completion({"role": "assistant", "content": None})
        ),
        lambda request: httpx2.Response(
            200, content=b'{"choices": [', headers={"Content-Type": "application/json"}
        ),
        lambda request: httpx2.Response(200, json={"id": "made-up", "choices": {}}),
    ],
    ids=[
        "not a success",
        "timeout",
        "not json",
        "no choice",
        "no text",
        "cut-off json",
        "choices not a list",
    ],
)
def test_a_reply_that_cannot_be_used_raises_and_no_text_is_returned(
    handler: Handler,
) -> None:
    with pytest.raises(GatewayError):
        model_answered_by(handler).complete(MESSAGES)
