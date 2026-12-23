"""The web service: `uvicorn --factory clausebook.http.app:production_app`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.routing import APIRoute
from structlog.processors import ExceptionRenderer
from structlog.tracebacks import ExceptionDictTransformer

from clausebook.config import Settings, get_settings
from clausebook.http.errors import ErrorBody, install_error_handlers
from clausebook.http.middleware import RequestMiddleware
from clausebook.http.routes import answers, contracts, review, status
from clausebook.llm.base import LanguageModel
from clausebook.mcp_server import create_mcp_server, mcp_http_app
from clausebook.services.container import connect_model, open_services

_MULTIPART_OVERHEAD = 100_000


def create_app(settings: Settings, model: LanguageModel | None) -> FastAPI:
    """Build the service. Tests pass their own settings and a scripted model."""
    configure_logging(settings)
    mcp = create_mcp_server()
    mcp_app = mcp_http_app(mcp, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with open_services(settings, model) as services, mcp.session_manager.run():
            app.state.services = services
            mcp_app.state.services = services
            yield

    app = FastAPI(
        title="Clausebook",
        description="Contract questions answered with quotes checked against the source.",
        version="1.0.0",
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
        responses={"default": {"model": ErrorBody, "description": "Any failure"}},
    )
    app.add_middleware(
        RequestMiddleware, max_body_bytes=settings.max_upload_bytes + _MULTIPART_OVERHEAD
    )
    install_error_handlers(app)
    for module in (status, contracts, answers, review):
        app.include_router(module.router)
    app.mount("/mcp", mcp_app)
    return app


def _operation_id(route: APIRoute) -> str:
    return route.name


def configure_logging(settings: Settings) -> None:
    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if settings.log_format == "json"
        else structlog.dev.ConsoleRenderer()
    )
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            # Without local variables, which hold questions and contract text.
            ExceptionRenderer(ExceptionDictTransformer(show_locals=False))
            if settings.log_format == "json"
            else structlog.processors.StackInfoRenderer(),
            renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


def production_app() -> FastAPI:
    settings = get_settings()
    return create_app(settings, connect_model(settings))
