"""Answer a question as a stream of checked statements.

prepare: search -> reuse a saved answer, or reserve part of the daily limits
stream:  call the model -> parse as it writes -> check each statement -> save

`prepare` can fail with a normal HTTP error. Once `stream` has started, a
failure has to be an event, because the response status is already sent.
"""

import asyncio
import hashlib
import json
import time
import uuid
from collections.abc import AsyncGenerator, Sequence
from contextlib import aclosing
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import asyncpg
import structlog

from clausebook.config import Settings
from clausebook.db import documents
from clausebook.domain.answer_parser import AnswerParser, Draft, ParsedMissing
from clausebook.domain.models import (
    Answer,
    AnswerCompleted,
    AnswerEvent,
    AnswerFailed,
    DraftText,
    EvidenceMissing,
    Passage,
    PassagesFound,
    Statement,
    StatementChecked,
    StatementWithheld,
    Timing,
    Usage,
    WithheldStatement,
)
from clausebook.llm.base import Finished, LanguageModel, ModelError, usage_of
from clausebook.llm.prompts import ANSWER_SYSTEM, PROMPT_VERSION, answer_prompt, label_passages
from clausebook.services.citations import check_statement
from clausebook.services.errors import ServiceError, not_found
from clausebook.services.ingestion import PIPELINE_VERSION
from clausebook.services.limits import Caller, DailyLimits, Reservation
from clausebook.services.retrieval import DEFAULT, RetrievalService, SearchConfig

log = structlog.get_logger()

_EXPECTED_OUTPUT_TOKENS = 900
_CHARS_PER_TOKEN = 3.2
"""Slightly pessimistic for English, so the reservation is rarely too small."""
_WAIT_FOR_SLOT_SECONDS = 8


@dataclass(frozen=True, slots=True)
class PreparedQuestion:
    question: str
    scope: list[str]
    owner: str | None
    """Set only if the answer draws on the visitor's own uploads, which makes it private."""
    searched: list[str]
    passages: list[Passage]
    cache_key: str
    retrieval_ms: int
    started: float
    saved: Answer | None = None
    reservation: Reservation | None = None


class AnsweringService:
    def __init__(
        self,
        pool: asyncpg.Pool,
        retrieval: RetrievalService,
        model: LanguageModel | None,
        limits: DailyLimits,
        settings: Settings,
    ) -> None:
        self._pool = pool
        self._retrieval = retrieval
        self._model = model
        self._limits = limits
        self._settings = settings
        self._slots = asyncio.Semaphore(settings.max_parallel_answers)

    async def prepare(
        self,
        caller: Caller | None,
        question: str,
        scope: Sequence[str] = (),
        *,
        owner: str | None = None,
        config: SearchConfig = DEFAULT,
        limit: int | None = None,
    ) -> PreparedQuestion:
        """Do everything that can still be refused with a status code.

        `caller` is None for the evals and for recording, which have no limits. They
        may set `owner` to use an upload, and `config` and `limit` to vary the search.
        """
        if self._model is None:
            raise ServiceError(
                "answers_unavailable",
                "This deployment has no model connected, so it cannot answer new questions.",
                503,
            )
        started = time.perf_counter()
        owner = caller.owner if caller else owner
        found = await self._retrieval.search(owner, question, scope, config, limit)
        if not found.searched:
            raise not_found("The contract")
        private = any(document_id.startswith("u-") for document_id in found.searched)
        prepared = PreparedQuestion(
            question=question,
            scope=list(scope),
            owner=owner if private else None,
            searched=found.searched,
            passages=found.passages,
            cache_key=self._cache_key(question, found.searched),
            retrieval_ms=_since(started),
            started=started,
        )
        if caller is None:
            return prepared
        if saved := await self._find_saved(prepared):
            return replace(prepared, saved=saved)
        reservation = await self._limits.reserve_question(caller, self._estimate(prepared))
        return replace(prepared, reservation=reservation)

    async def stream(self, prepared: PreparedQuestion) -> AsyncGenerator[AnswerEvent]:
        if prepared.saved:
            yield AnswerCompleted(answer=prepared.saved)
            return
        yield PassagesFound(searched=prepared.searched, passages=prepared.passages)
        try:
            async with asyncio.timeout(_WAIT_FOR_SLOT_SECONDS):
                await self._slots.acquire()
        except TimeoutError:
            yield await self._fail(prepared, "busy", "Too many questions at once. Try again soon.")
            return
        try:
            async with aclosing(self._answer(prepared)) as events:
                async for event in events:
                    yield event
        except ModelError as error:
            yield await self._fail(prepared, "model_failed", str(error))
        except Exception:
            log.exception("answer_crashed")
            yield await self._fail(prepared, "internal", "Something went wrong. Try again.")
        finally:
            self._slots.release()

    async def _answer(self, prepared: PreparedQuestion) -> AsyncGenerator[AnswerEvent]:
        assert self._model is not None  # Checked in `prepare`.
        labelled = label_passages(prepared.passages)
        parser = AnswerParser()
        statements: list[Statement] = []
        withheld: list[WithheldStatement] = []
        missing: list[str] = []
        first_statement_ms: int | None = None
        usage: Usage | None = None

        prompt = answer_prompt(prepared.question, labelled)
        # `aclosing` ends the model request at once when the visitor cancels. A plain
        # `async for` would leave it running until the garbage collector got to it.
        async with aclosing(self._model.generate(ANSWER_SYSTEM, prompt)) as pieces:
            async for piece in pieces:
                if isinstance(piece, Finished):
                    usage = piece.usage
                    continue
                for parsed in parser.feed(piece.text):
                    if isinstance(parsed, Draft):
                        yield DraftText(text=parsed.text)
                    elif isinstance(parsed, ParsedMissing):
                        missing.append(parsed.text)
                        yield EvidenceMissing(text=parsed.text)
                    else:
                        checked = await check_statement(self._pool, parsed, labelled)
                        if isinstance(checked, Statement):
                            statements.append(checked)
                            first_statement_ms = first_statement_ms or _since(prepared.started)
                            yield StatementChecked(statement=checked)
                        else:
                            withheld.append(checked)
                            yield StatementWithheld(withheld=checked)

        if usage is None:
            raise ModelError("The answer was cut off before it was complete. Try again.")
        if not statements and not missing:
            missing.append("The contracts that were searched do not clearly answer this question.")
        answer = Answer(
            id=str(uuid.uuid4()),
            question=prepared.question,
            scope=prepared.scope,
            searched=prepared.searched,
            statements=statements,
            withheld=withheld,
            missing=" ".join(missing) or None,
            passages=prepared.passages,
            model=self._model.name,
            origin="live",
            created_at=datetime.now(UTC),
            timing=Timing(
                retrieval_ms=prepared.retrieval_ms,
                first_statement_ms=first_statement_ms,
                total_ms=_since(prepared.started),
            ),
            usage=usage,
        )
        if prepared.reservation:
            await self._limits.settle(prepared.reservation, usage.cost_usd)
            await self._save(prepared, answer)
        log.info(
            "question_answered",
            statements=len(statements),
            withheld=len(withheld),
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=usage.cost_usd,
            total_ms=answer.timing.total_ms,
        )
        yield AnswerCompleted(answer=answer)

    async def get_saved(self, owner: str | None, answer_id: uuid.UUID) -> Answer:
        payload = await self._pool.fetchval(
            "SELECT payload FROM answers WHERE id = $1"
            " AND (owner IS NULL OR (owner = $2 AND expires_at > now()))",
            answer_id,
            owner,
        )
        if payload is None:
            raise not_found("This answer")
        return Answer.model_validate({**payload, "origin": "saved"})

    async def _fail(self, prepared: PreparedQuestion, code: str, message: str) -> AnswerFailed:
        if prepared.reservation:
            await self._limits.give_back(prepared.reservation)
        log.warning("question_failed", code=code)
        return AnswerFailed(code=code, message=message)

    async def _find_saved(self, prepared: PreparedQuestion) -> Answer | None:
        payload = await self._pool.fetchval(
            "SELECT payload FROM answers WHERE cache_key = $1 AND owner IS NOT DISTINCT FROM $2"
            " AND (expires_at IS NULL OR expires_at > now())",
            prepared.cache_key,
            prepared.owner,
        )
        return Answer.model_validate({**payload, "origin": "saved"}) if payload else None

    async def _save(self, prepared: PreparedQuestion, answer: Answer) -> None:
        """Keep the answer for its link and for the next person who asks the same."""
        expires_at = None
        if prepared.owner:
            expiries = [
                document.expires_at
                for document in await documents.list_visible(self._pool, prepared.owner)
                if document.expires_at and document.id in prepared.searched
            ]
            if not expiries:  # The upload was removed while the answer was being written.
                return
            expires_at = min(expiries)
        await self._pool.execute(
            "INSERT INTO answers (id, cache_key, owner, expires_at, payload)"
            " VALUES ($1, $2, $3, $4, $5) ON CONFLICT DO NOTHING",
            uuid.UUID(answer.id),
            prepared.cache_key,
            prepared.owner,
            expires_at,
            answer.model_dump(mode="json"),
        )

    def _cache_key(self, question: str, searched: Sequence[str]) -> str:
        """The same words about the same contracts, under the same prompt, model and index."""
        parts = [
            " ".join(question.lower().split()).rstrip("?. "),
            sorted(searched),
            self._model.name if self._model else None,
            self._settings.answer_effort,
            PROMPT_VERSION,
            PIPELINE_VERSION,
        ]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()

    def _estimate(self, prepared: PreparedQuestion) -> float:
        assert self._model is not None
        characters = len(ANSWER_SYSTEM) + sum(len(p.text) + 150 for p in prepared.passages)
        tokens = round(characters / _CHARS_PER_TOKEN)
        return usage_of(self._model.name, tokens, _EXPECTED_OUTPUT_TOKENS).cost_usd


def _since(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)
