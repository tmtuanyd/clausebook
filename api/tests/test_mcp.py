"""The MCP server, used by the official MCP client over both transports."""

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from mcp.client import Client
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client

from tests.pdf_builder import SERVICES_AGREEMENT, build_pdf


@asynccontextmanager
async def connect(transport: str, service_url: str, database_url: str) -> AsyncIterator[Client]:
    if transport == "http":
        target: Any = streamable_http_client(f"{service_url}/mcp/")
    else:
        target = stdio_client(
            StdioServerParameters(
                command=sys.executable,
                args=["-m", "clausebook.mcp_server"],
                env={**os.environ, "DATABASE_URL": database_url},
            )
        )
    async with Client(target) as client:
        yield client


async def call(client: Client, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    assert result.structured_content is not None
    content: dict[str, Any] = result.structured_content
    return content


@pytest.mark.parametrize("transport", ["stdio", "http"])
async def test_an_agent_can_search_read_and_check_a_quote(
    transport: str, service_url: str, database_url: str
) -> None:
    async with connect(transport, service_url, database_url) as client:
        tools = {tool.name for tool in (await client.list_tools()).tools}
        assert tools == {"list_contracts", "search_contracts", "get_passage", "check_quote"}

        query = {"query": "What notice does Bluefly give IBM to leave without cause?"}
        found = (await call(client, "search_contracts", query))["result"]
        assert {passage["contract_id"] for passage in found} == {"bluefly-ibm"}
        passage_id = found[0]["passage_id"]
        assert (await call(client, "get_passage", {"passage_id": passage_id}))["before"]

        quote = "at least one month's prior written notice to IBM"
        arguments = {"contract_id": "bluefly-ibm", "quote": quote}
        assert (await call(client, "check_quote", arguments))["page"] == 2
        arguments["quote"] = "at least two months prior written notice to IBM"
        assert (await call(client, "check_quote", arguments))["result"] == "not_found"

        unknown = await client.call_tool("get_passage", {"passage_id": "nope"})
        assert unknown.is_error


async def test_searches_over_http_are_throttled(
    service_url: str, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 41 real searches can take longer than the one-minute window on a slow machine.
    monkeypatch.setattr("clausebook.services.limits.time", SimpleNamespace(monotonic=lambda: 0.0))
    async with connect("http", service_url, database_url) as client:
        results = [
            await client.call_tool("search_contracts", {"query": "liability cap"})
            for _ in range(41)
        ]
    assert [result.is_error for result in results] == [False] * 40 + [True]


async def test_uploads_cannot_be_reached(
    visitor: httpx.AsyncClient, service_url: str, database_url: str
) -> None:
    files = {"file": ("Harbor.pdf", build_pdf(SERVICES_AGREEMENT), "application/pdf")}
    contract = (await visitor.post("/api/contracts", files=files)).json()
    async with connect("http", service_url, database_url) as client:
        assert contract["id"] not in str(await call(client, "list_contracts", {}))
        arguments = {"query": "Harbor Studio website", "contract_ids": [contract["id"]]}
        assert (await call(client, "search_contracts", arguments))["result"] == []
        refused = await client.call_tool("get_passage", {"passage_id": f"{contract['id']}:c0"})
        assert refused.is_error
