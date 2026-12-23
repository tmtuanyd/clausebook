from typing import Annotated

from fastapi import APIRouter, Query

from clausebook.db import documents
from clausebook.http.deps import CallerDep, ServicesDep
from clausebook.http.routes.contracts import contract_of
from clausebook.http.schemas import DecisionRequest, ReviewColumnInfo, ReviewTable
from clausebook.services.errors import ServiceError
from clausebook.services.review import COLUMNS, Decision, ReviewCell

router = APIRouter(prefix="/api/review", tags=["review"])


def column_infos() -> list[ReviewColumnInfo]:
    return [ReviewColumnInfo(key=c.key, label=c.label, question=c.question) for c in COLUMNS]


@router.get("")
async def get_table(caller: CallerDep, services: ServicesDep) -> ReviewTable:
    return ReviewTable(
        columns=column_infos(),
        contracts=[
            contract_of(row) for row in await documents.list_visible(services.pool, caller.owner)
        ],
        cells=await services.review.cells(caller.owner),
        decisions=await services.review.decisions(caller.owner),
    )


@router.post("/{contract_id}")
async def fill_row(contract_id: str, caller: CallerDep, services: ServicesDep) -> list[ReviewCell]:
    """Read one of your uploads into the table. Uses one of the day's questions."""
    return await services.review.fill_row(caller, contract_id)


@router.put("/{contract_id}/{column_key}")
async def decide(
    contract_id: str,
    column_key: str,
    body: DecisionRequest,
    caller: CallerDep,
    services: ServicesDep,
) -> Decision:
    if (body.status == "corrected") != (body.value is not None):
        raise ServiceError(
            "invalid_request", "A correction needs a value, and an acceptance has none.", 422
        )
    return await services.review.decide(
        caller.owner, contract_id, column_key, body.status, body.value, body.expected_version
    )


@router.delete("/{contract_id}/{column_key}", status_code=204)
async def undecide(
    contract_id: str,
    column_key: str,
    expected_version: Annotated[int, Query(ge=1)],
    caller: CallerDep,
    services: ServicesDep,
) -> None:
    await services.review.undecide(caller.owner, contract_id, column_key, expected_version)
