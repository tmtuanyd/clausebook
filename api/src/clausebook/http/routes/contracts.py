from typing import Annotated

from fastapi import APIRouter, Query, Response, UploadFile

from clausebook.db import chunks, documents
from clausebook.domain.document import highlight
from clausebook.http.deps import CallerDep, ServicesDep
from clausebook.http.schemas import ClauseSummary, Contract, PassageHighlights
from clausebook.services.errors import not_found

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


def contract_of(row: documents.DocumentRow) -> Contract:
    return Contract(
        id=row.id,
        title=row.title,
        kind=row.kind,
        page_count=row.page_count,
        clause_count=row.clause_count,
        expires_at=row.expires_at,
    )


@router.get("")
async def list_contracts(caller: CallerDep, services: ServicesDep) -> list[Contract]:
    rows = await documents.list_visible(services.pool, caller.owner)
    return [contract_of(row) for row in rows]


@router.post("", status_code=201)
async def upload_contract(file: UploadFile, caller: CallerDep, services: ServicesDep) -> Contract:
    """Index a PDF for this visitor only. It is deleted after a day."""
    await services.limits.count_upload(caller)
    data = await file.read(services.settings.max_upload_bytes + 1)
    row = await services.ingestion.add_upload(caller.owner, file.filename or "", data)
    return contract_of(row)


@router.delete("/{contract_id}", status_code=204)
async def delete_contract(contract_id: str, caller: CallerDep, services: ServicesDep) -> None:
    if not await documents.delete_own(services.pool, caller.owner, contract_id):
        raise not_found("The contract")


@router.get("/{contract_id}/file", response_class=Response)
async def get_file(contract_id: str, caller: CallerDep, services: ServicesDep) -> Response:
    """The PDF of one of the visitor's own uploads."""
    data = await documents.get_file(services.pool, caller.owner, contract_id)
    if data is None:
        raise not_found("The file")
    return Response(
        data,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, max-age=3600",
            "Content-Disposition": "inline",
            # The default policy forbids everything, and a browser's PDF viewer needs styles.
            "Content-Security-Policy": "frame-ancestors 'none'",
        },
    )


@router.get("/{contract_id}/clauses")
async def list_clauses(
    contract_id: str, caller: CallerDep, services: ServicesDep
) -> list[ClauseSummary]:
    rows = await chunks.list_clauses(services.pool, caller.owner, contract_id)
    if not rows:
        raise not_found("The contract")
    return [
        ClauseSummary(
            id=row.id, heading=row.heading, page=row.page, start=row.text_start, end=row.text_end
        )
        for row in rows
    ]


@router.get("/{contract_id}/highlights")
async def get_highlights(
    contract_id: str,
    start: Annotated[int, Query(ge=0)],
    end: Annotated[int, Query(gt=0)],
    caller: CallerDep,
    services: ServicesDep,
) -> PassageHighlights:
    """Where a range of text is on the pages."""
    if await documents.get_visible(services.pool, caller.owner, contract_id) is None:
        raise not_found("The contract")
    pages = await documents.pages_between(services.pool, contract_id, start, end)
    return PassageHighlights(highlights=highlight(pages, start, end))
