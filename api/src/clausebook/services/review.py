"""The review table: one row per contract, one column per question.

What the model read and what a person decided are stored apart. A person's
decision is private to that visitor and never changes the model's finding.
"""

from contextlib import aclosing
from datetime import datetime
from typing import Literal

import asyncpg
import structlog
from pydantic import Field

from clausebook.db import documents
from clausebook.domain.answer_parser import AnswerParser, ParsedMissing, ParsedStatement
from clausebook.domain.models import Citation, Model, Passage, Statement, Usage
from clausebook.llm.base import Finished, LanguageModel, ModelError, usage_of
from clausebook.llm.prompts import REVIEW_SYSTEM, ReviewColumn, label_passages, review_prompt
from clausebook.services.citations import check_statement
from clausebook.services.errors import ServiceError, not_found
from clausebook.services.limits import Caller, DailyLimits
from clausebook.services.retrieval import RetrievalService

log = structlog.get_logger()

COLUMNS = (
    ReviewColumn("governing_law", "Governing law", "Which law governs the contract?"),
    ReviewColumn(
        "term", "Initial term", "What is the initial term, or when does the contract end?"
    ),
    ReviewColumn(
        "renewal", "Renewal", "Does the contract renew, for how long, and with what notice?"
    ),
    ReviewColumn(
        "convenience",
        "Exit without cause",
        "Who can terminate for convenience, without a reason, and with what notice?",
    ),
    ReviewColumn(
        "liability_cap",
        "Liability cap",
        "Is there a maximum amount of liability, and how is it calculated?",
    ),
    ReviewColumn("assignment", "Assignment", "Is consent needed to assign the contract?"),
    ReviewColumn("audit", "Audit rights", "Who can inspect or audit the other's records?"),
    ReviewColumn("insurance", "Insurance", "Who must carry insurance, and of what amount?"),
)
_COLUMN_KEYS = {column.key for column in COLUMNS}
_PASSAGES_PER_COLUMN = 4

CellState = Literal["found", "not_found", "unverified"]
DecisionStatus = Literal["accepted", "corrected"]


class ReviewCell(Model):
    document_id: str
    column_key: str
    state: CellState = Field(
        description="unverified: the model gave a finding whose quote is not in the source."
    )
    value: str | None
    citations: list[Citation]
    model: str


class Decision(Model):
    document_id: str
    column_key: str
    status: DecisionStatus
    value: str | None
    version: int = Field(description="Rises with each change, to detect edits from another tab.")
    updated_at: datetime


class ReviewService:
    def __init__(
        self,
        pool: asyncpg.Pool,
        retrieval: RetrievalService,
        model: LanguageModel | None,
        limits: DailyLimits,
    ) -> None:
        self.pool = pool
        self._retrieval = retrieval
        self._model = model
        self._limits = limits

    async def cells(self, owner: str) -> list[ReviewCell]:
        rows = await self.pool.fetch(
            f"SELECT r.payload FROM review_cells r JOIN documents d ON d.id = r.document_id"
            f" WHERE {documents.VISIBLE}",
            owner,
        )
        return [ReviewCell.model_validate(row["payload"]) for row in rows]

    async def fill_row(self, caller: Caller, document_id: str) -> list[ReviewCell]:
        """Read the visitor's own upload with the model. Counts as one question.

        The cells of the prepared contracts are shared by all visitors, so nobody may
        have them read again.
        """
        if self._model is None:
            raise ServiceError(
                "answers_unavailable",
                "This deployment has no model connected, so it cannot read new contracts.",
                503,
            )
        document = await documents.get_visible(self.pool, caller.owner, document_id)
        if document is None or document.expires_at is None:
            raise not_found("This upload")
        expected = usage_of(self._model.name, 9_000, 1_200).cost_usd
        reservation = await self._limits.reserve_question(caller, expected)
        try:
            cells, usage = await self.read_contract(caller.owner, document_id)
        except ModelError as error:
            await self._limits.give_back(reservation)
            raise ServiceError("model_failed", str(error), 502) from error
        await self._limits.settle(reservation, usage.cost_usd)
        await store_cells(self.pool, cells)
        return cells

    async def read_contract(
        self, owner: str | None, document_id: str
    ) -> tuple[list[ReviewCell], Usage]:
        """One model call per contract: the columns share passages, so this is cheaper."""
        assert self._model is not None
        passages: dict[str, Passage] = {}
        for column in COLUMNS:
            found = await self._retrieval.search(
                owner, column.question, [document_id], limit=_PASSAGES_PER_COLUMN
            )
            passages.update({passage.chunk_id: passage for passage in found.passages})
        labelled = label_passages(sorted(passages.values(), key=lambda passage: passage.start))

        parser = AnswerParser()
        cells: dict[str, ReviewCell] = {}
        usage: Usage | None = None
        prompt = review_prompt(COLUMNS, labelled)
        async with aclosing(self._model.generate(REVIEW_SYSTEM, prompt)) as pieces:
            async for piece in pieces:
                if isinstance(piece, Finished):
                    usage = piece.usage
                    continue
                for parsed in parser.feed(piece.text):
                    if (
                        isinstance(parsed, (ParsedStatement, ParsedMissing))
                        and parsed.about in _COLUMN_KEYS
                    ):
                        cells[parsed.about] = await self._cell(document_id, parsed, labelled)
        if usage is None or len(cells) < len(COLUMNS):
            raise ModelError("The contract was not read completely. Try again.")
        log.info("contract_reviewed", document_id=document_id, cost_usd=usage.cost_usd)
        return [cells[column.key] for column in COLUMNS], usage

    async def _cell(
        self,
        document_id: str,
        parsed: ParsedStatement | ParsedMissing,
        labelled: dict[str, Passage],
    ) -> ReviewCell:
        assert self._model is not None
        assert parsed.about is not None
        state: CellState = "not_found"
        value: str | None = None
        citations: list[Citation] = []
        if isinstance(parsed, ParsedStatement):
            checked = await check_statement(self.pool, parsed, labelled)
            value = checked.text
            if isinstance(checked, Statement):
                state, citations = "found", checked.citations
            else:
                state = "unverified"
        return ReviewCell(
            document_id=document_id,
            column_key=parsed.about,
            state=state,
            value=value,
            citations=citations,
            model=self._model.name,
        )

    async def decisions(self, owner: str) -> list[Decision]:
        rows = await self.pool.fetch(
            "SELECT document_id, column_key, status, value, version, updated_at"
            " FROM review_decisions WHERE owner = $1",
            owner,
        )
        return [Decision.model_validate(dict(row)) for row in rows]

    async def decide(
        self,
        owner: str,
        document_id: str,
        column_key: str,
        status: DecisionStatus,
        value: str | None,
        expected_version: int,
    ) -> Decision:
        """Save a decision, unless it was changed since the visitor last saw it.

        `expected_version` is 0 for a cell without a decision. The comparison is part
        of the write, so of two edits at the same moment exactly one succeeds.
        """
        await self._check_cell(owner, document_id, column_key)
        row = await self.pool.fetchrow(
            """
            INSERT INTO review_decisions AS r (owner, document_id, column_key, status, value)
            SELECT $1, $2, $3, $4, $5 WHERE $6 = 0
                OR EXISTS (SELECT 1 FROM review_decisions
                           WHERE owner = $1 AND document_id = $2 AND column_key = $3)
            ON CONFLICT (owner, document_id, column_key) DO UPDATE
                SET status = excluded.status, value = excluded.value,
                    version = r.version + 1, updated_at = now()
                WHERE r.version = $6
            RETURNING document_id, column_key, status, value, version, updated_at
            """,
            owner,
            document_id,
            column_key,
            status,
            value,
            expected_version,
        )
        if row is None:
            raise _changed_elsewhere()
        return Decision.model_validate(dict(row))

    async def undecide(
        self, owner: str, document_id: str, column_key: str, expected_version: int
    ) -> None:
        result = await self.pool.execute(
            "DELETE FROM review_decisions"
            " WHERE owner = $1 AND document_id = $2 AND column_key = $3 AND version = $4",
            owner,
            document_id,
            column_key,
            expected_version,
        )
        if result == "DELETE 0":
            raise _changed_elsewhere()

    async def _check_cell(self, owner: str, document_id: str, column_key: str) -> None:
        if (
            column_key not in _COLUMN_KEYS
            or await documents.get_visible(self.pool, owner, document_id) is None
        ):
            raise not_found("This cell")


async def store_cells(pool: asyncpg.Pool, cells: list[ReviewCell]) -> None:
    await pool.executemany(
        "INSERT INTO review_cells VALUES ($1, $2, $3)"
        " ON CONFLICT (document_id, column_key) DO UPDATE SET payload = excluded.payload",
        [(cell.document_id, cell.column_key, cell.model_dump(mode="json")) for cell in cells],
    )


def _changed_elsewhere() -> ServiceError:
    return ServiceError(
        "changed_elsewhere", "This cell was changed in another tab. It has been reloaded.", 409
    )
