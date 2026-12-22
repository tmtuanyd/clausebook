"""Claude through the developer's own Claude Code login, for local use only.

It lets someone without an API key run the live flow, record answers and run
the evals on their own machine. A deployment must use an API key instead: the
login belongs to a person, and the package is a development dependency.
"""

import tempfile
from collections.abc import AsyncGenerator
from contextlib import aclosing
from typing import Literal, cast

from claude_agent_sdk import ClaudeAgentOptions, Message, ResultMessage, StreamEvent, query

from clausebook.llm.base import Finished, ModelError, TextPiece, check_model, usage_of


class ClaudeLoginModel:
    def __init__(self, model: str, effort: Literal["low", "medium", "high"]) -> None:
        check_model(model)
        self.name = model
        self._effort = effort

    async def generate(self, system: str, prompt: str) -> AsyncGenerator[TextPiece | Finished]:
        options = ClaudeAgentOptions(
            model=self.name,
            system_prompt=system,
            effort=self._effort,
            # A plain model call: no tools, no MCP servers, no personal settings or memory.
            tools=[],
            strict_mcp_config=True,
            setting_sources=[],
            max_turns=1,
            include_partial_messages=True,
            cwd=tempfile.gettempdir(),
        )
        # `query` is written as an async generator but typed as a plain iterator.
        source = cast(AsyncGenerator[Message], query(prompt=prompt, options=options))
        async with aclosing(source) as messages:
            async for message in messages:
                if isinstance(message, StreamEvent):
                    delta = message.event.get("delta", {})
                    if delta.get("type") == "text_delta":
                        yield TextPiece(delta["text"])
                elif isinstance(message, ResultMessage):
                    if message.is_error:
                        raise ModelError(f"Claude Code reported: {message.result}")
                    usage = message.usage or {}
                    read = sum(
                        usage.get(key, 0)
                        for key in (
                            "input_tokens",
                            "cache_creation_input_tokens",
                            "cache_read_input_tokens",
                        )
                    )
                    yield Finished(usage_of(self.name, read, usage.get("output_tokens", 0)))
