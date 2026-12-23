"""The real Anthropic SDK against a local server that speaks its streaming format."""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Any

import pytest
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from clausebook.llm.anthropic_api import AnthropicModel
from clausebook.llm.base import Finished, ModelError, TextPiece
from tests.conftest import running


class FakeAnthropic:
    def __init__(self) -> None:
        self.stop_reason = "end_turn"
        self.statuses: list[int] = []
        """Answered first, one for each request, before a normal reply."""
        self.hang = False
        self.requests: list[dict[str, Any]] = []
        self.disconnected = asyncio.Event()
        self.app = FastAPI()
        self.app.post("/v1/messages")(self.reply)

    async def reply(self, request: Request) -> Response:
        self.requests.append(await request.json())
        if self.statuses:
            error = {"type": "error", "error": {"type": "api_error", "message": "x"}}
            return JSONResponse(error, self.statuses.pop(0), {"retry-after-ms": "1"})
        return StreamingResponse(self._events(), media_type="text/event-stream")

    async def _events(self) -> AsyncIterator[str]:
        message: dict[str, Any] = {
            "id": "msg_1", "type": "message", "role": "assistant", "content": [],
            "model": "claude-opus-5-6", "stop_reason": None, "stop_sequence": None,
            "usage": {"input_tokens": 1000, "output_tokens": 1},
        }  # fmt: skip
        delta = {"type": "content_block_delta", "index": 0}
        events: list[dict[str, Any]] = [
            {"type": "message_start", "message": message},
            {
                "type": "content_block_start",
                "index": 0,
                "content_block": {"type": "text", "text": ""},
            },
            {**delta, "delta": {"type": "text_delta", "text": "<statement>One "}},
            {**delta, "delta": {"type": "text_delta", "text": "month"}},
        ]
        for event in events:
            yield _sse(event)
        if self.hang:
            try:
                await asyncio.sleep(30)
            finally:
                self.disconnected.set()
        yield _sse({"type": "content_block_stop", "index": 0})
        end = {"stop_reason": self.stop_reason, "stop_sequence": None}
        yield _sse({"type": "message_delta", "delta": end, "usage": {"output_tokens": 200}})
        yield _sse({"type": "message_stop"})


def _sse(event: dict[str, Any]) -> str:
    return f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"


@pytest.fixture
def fake() -> FakeAnthropic:
    return FakeAnthropic()


@pytest.fixture
async def model(fake: FakeAnthropic) -> AsyncIterator[AnthropicModel]:
    async with running(fake.app) as url:
        yield AnthropicModel("test", "claude-opus-5-6", "low", timeout_seconds=5, base_url=url)


async def generate(model: AnthropicModel) -> list[TextPiece | Finished]:
    return [piece async for piece in model.generate("Rules", "Question")]


async def test_streams_text_and_reports_what_it_cost(
    model: AnthropicModel, fake: FakeAnthropic
) -> None:
    *text, finished = await generate(model)
    assert text == [TextPiece("<statement>One "), TextPiece("month")]
    assert isinstance(finished, Finished)
    assert (finished.usage.input_tokens, finished.usage.output_tokens) == (1000, 200)
    assert finished.usage.cost_usd > 0
    [request] = fake.requests
    assert (request["system"], request["output_config"]) == ("Rules", {"effort": "low"})


async def test_retries_a_short_failure(model: AnthropicModel, fake: FakeAnthropic) -> None:
    fake.statuses = [529, 500]
    assert isinstance((await generate(model))[-1], Finished)
    assert len(fake.requests) == 3


@pytest.mark.parametrize(
    ("statuses", "stop_reason", "message"),
    [
        ([429] * 3, "end_turn", "too many requests"),
        ([500] * 3, "end_turn", "could not be reached"),
        ([401], "end_turn", "could not be reached"),
        ([], "max_tokens", "cut off"),
        ([], "refusal", "declined"),
    ],
)
async def test_every_failure_becomes_a_message_for_the_visitor(
    model: AnthropicModel,
    fake: FakeAnthropic,
    statuses: list[int],
    stop_reason: str,
    message: str,
) -> None:
    fake.statuses, fake.stop_reason = list(statuses), stop_reason
    with pytest.raises(ModelError, match=message):
        await generate(model)


async def test_leaving_early_closes_the_request(model: AnthropicModel, fake: FakeAnthropic) -> None:
    fake.hang = True
    async with aclosing(model.generate("Rules", "Question")) as pieces:
        await anext(pieces)
    await asyncio.wait_for(fake.disconnected.wait(), timeout=2)
