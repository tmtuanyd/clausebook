"""Claude through the Messages API. This is what a deployment uses."""

from collections.abc import AsyncGenerator
from typing import Literal

import anthropic
import structlog

from clausebook.llm.base import Finished, ModelError, TextPiece, check_model, usage_of

log = structlog.get_logger()

_MAX_TOKENS = 16_000
"""Covers thinking as well as the answer. Answers themselves are a few hundred tokens."""


class AnthropicModel:
    def __init__(
        self,
        api_key: str,
        model: str,
        effort: Literal["low", "medium", "high"],
        timeout_seconds: float,
        base_url: str | None = None,
    ) -> None:
        check_model(model)
        self.name = model
        self._effort = effort
        # The SDK retries connection errors, 429 and 5xx twice, with backoff.
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key, timeout=timeout_seconds, max_retries=2, base_url=base_url
        )

    async def generate(self, system: str, prompt: str) -> AsyncGenerator[TextPiece | Finished]:
        try:
            # Leaving this block, also when the generator is closed early, ends the request.
            async with self._client.beta.messages.stream(
                model=self.name,
                max_tokens=_MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={"effort": self._effort},
                # If a safety classifier declines by mistake, another model takes over.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                async for text in stream.text_stream:
                    yield TextPiece(text)
                message = await stream.get_final_message()
        except anthropic.RateLimitError as error:
            raise ModelError("The model is receiving too many requests. Try again soon.") from error
        except anthropic.APITimeoutError as error:
            raise ModelError("The model took too long to answer. Try again.") from error
        except anthropic.APIError as error:
            log.error("model_request_failed", error=type(error).__name__)
            raise ModelError("The model could not be reached. Try again soon.") from error

        if message.stop_reason == "refusal":
            raise ModelError("The model declined to answer this question.")
        if message.stop_reason != "end_turn":
            raise ModelError("The answer was cut off before it was complete. Try again.")
        yield Finished(usage_of(self.name, message.usage.input_tokens, message.usage.output_tokens))
