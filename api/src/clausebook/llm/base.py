"""The one interface between this application and a language model."""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from typing import Protocol

from clausebook.domain.models import Usage

# Dollars per million tokens (input, output), from Anthropic's price list, December 2026.
_PRICES = {
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-haiku-5-5": (0.1, 0.5),
}


@dataclass(frozen=True, slots=True)
class TextPiece:
    text: str


@dataclass(frozen=True, slots=True)
class Finished:
    usage: Usage


class ModelError(Exception):
    """The model gave no usable answer. The message is safe to show to a visitor."""


class LanguageModel(Protocol):
    """Anything that can turn a prompt into streamed text.

    A Protocol is Python's structural interface: a class fits if it has these
    members, without naming the protocol, as with an `interface` in TypeScript.
    """

    @property
    def name(self) -> str: ...

    def generate(self, system: str, prompt: str) -> AsyncGenerator[TextPiece | Finished]:
        """Yield text as it arrives, then exactly one `Finished`.

        Closing the generator early must stop the request to the model.
        """
        ...


def check_model(model: str) -> None:
    """Fail at start-up, not on the first question, if the daily budget cannot be computed."""
    if model not in _PRICES:
        raise ValueError(f"No price is known for {model}. Add it to clausebook/llm/base.py.")


def usage_of(model: str, input_tokens: int, output_tokens: int) -> Usage:
    input_price, output_price = _PRICES[model]
    cost = (input_tokens * input_price + output_tokens * output_price) / 1_000_000
    return Usage(input_tokens=input_tokens, output_tokens=output_tokens, cost_usd=round(cost, 6))
