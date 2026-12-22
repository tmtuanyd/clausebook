import uuid
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.sse import EventSourceResponse

from clausebook.domain.models import Answer
from clausebook.http.deps import CallerDep, ServicesDep
from clausebook.http.schemas import AnswerEventMessage, AskRequest, SearchResponse
from clausebook.services.answering import PreparedQuestion

router = APIRouter(prefix="/api", tags=["answers"])


async def prepare(body: AskRequest, caller: CallerDep, services: ServicesDep) -> PreparedQuestion:
    """Runs before the response starts, so a refusal still gets a proper status code."""
    return await services.answering.prepare(caller, body.question, body.scope)


@router.post("/answers", response_class=EventSourceResponse)
async def ask(
    prepared: Annotated[PreparedQuestion, Depends(prepare)], services: ServicesDep
) -> AsyncIterable[AnswerEventMessage]:
    """Answer a question as a stream of server-sent events.

    Closing the connection cancels the model request.
    """
    async for event in services.answering.stream(prepared):
        yield AnswerEventMessage(event)


@router.get("/answers/{answer_id}")
async def get_answer(answer_id: uuid.UUID, caller: CallerDep, services: ServicesDep) -> Answer:
    """A saved answer, for its link. Answers about an upload are visible to its owner only."""
    return await services.answering.get_saved(caller.owner, answer_id)


@router.post("/search")
async def search(body: AskRequest, caller: CallerDep, services: ServicesDep) -> SearchResponse:
    """The passages for a question, without an answer. Works without a model."""
    services.throttle.check(caller.address)
    found = await services.retrieval.search(caller.owner, body.question, body.scope)
    return SearchResponse(searched=found.searched, passages=found.passages)
