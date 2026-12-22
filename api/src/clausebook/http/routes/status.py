from fastapi import APIRouter

from clausebook.http.deps import CallerDep, ServicesDep
from clausebook.http.schemas import Capabilities, Health
from clausebook.services.errors import ServiceError

router = APIRouter(tags=["status"])


@router.get("/healthz")
async def alive() -> dict[str, str]:
    """The process is up. Does not touch the database."""
    return {"status": "ok"}


@router.get("/readyz")
async def ready(services: ServicesDep) -> Health:
    """The service can answer: the database is reachable and the collection is indexed."""
    contracts = await services.pool.fetchval("SELECT count(*) FROM documents WHERE owner IS NULL")
    if not contracts:
        raise ServiceError("internal", "The contract collection has not been indexed.", 503)
    return Health(status="ok", contracts=contracts)


@router.get("/api/capabilities")
async def get_capabilities(caller: CallerDep, services: ServicesDep) -> Capabilities:
    settings = services.settings
    return Capabilities(
        answers=services.model is not None,
        model=services.model.name if services.model else None,
        questions_left=await services.limits.questions_left(caller) if services.model else 0,
        max_upload_bytes=settings.max_upload_bytes,
        max_upload_pages=settings.max_upload_pages,
        max_uploads=settings.max_uploads_per_visitor,
        upload_lifetime_hours=settings.upload_lifetime_hours,
    )
