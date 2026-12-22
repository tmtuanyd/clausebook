"""Types shared by every layer. They are also the public API schema.

Everything here is a frozen Pydantic model, so a value that reaches the
domain code has already been validated and cannot be changed by accident.
"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Rect(Model):
    """A rectangle as fractions of the page, measured from the top left corner."""

    x: float
    y: float
    width: float
    height: float


class PageHighlight(Model):
    page: int
    rects: list[Rect]


class Citation(Model):
    """A passage that the server has found, word for word, in the source document."""

    document_id: str
    document_title: str
    clause: str
    page: int
    quote: str = Field(description="Copied from the source document, not from the model.")
    start: int
    end: int
    highlights: list[PageHighlight]


class Statement(Model):
    text: str
    citations: list[Citation] = Field(min_length=1)
    unsupported_figures: list[str] = Field(
        default_factory=list,
        description="Numbers in the statement that its quoted passages do not contain.",
    )
    removed_quotes: int = Field(
        default=0, description="Quotes of this statement that were not found in the source."
    )


WithheldReason = Literal["no_quote", "quote_not_found", "quote_too_short"]


class WithheldStatement(Model):
    """Something the model wrote that failed the check, so it is not part of the answer."""

    text: str
    reason: WithheldReason
    attempted_quotes: list[str]


class Passage(Model):
    """A clause the search returned, with how each search ranked it."""

    chunk_id: str
    document_id: str
    document_title: str
    clause: str
    page: int
    text: str
    start: int
    end: int
    keyword_rank: int | None = None
    vector_rank: int | None = None


class Usage(Model):
    input_tokens: int
    output_tokens: int
    cost_usd: float


class Timing(Model):
    retrieval_ms: int
    first_statement_ms: int | None
    total_ms: int


AnswerOrigin = Literal["live", "saved", "recorded"]


class Answer(Model):
    id: str
    question: str
    scope: list[str] = Field(description="Documents the visitor chose; empty means all.")
    searched: list[str] = Field(description="Documents that were actually searched.")
    statements: list[Statement]
    withheld: list[WithheldStatement]
    missing: str | None = Field(description="What the contracts do not say, if anything.")
    passages: list[Passage]
    model: str
    origin: AnswerOrigin
    created_at: datetime
    timing: Timing
    usage: Usage


# --- Events of the answer stream -------------------------------------------------------------


class PassagesFound(Model):
    type: Literal["passages"] = "passages"
    searched: list[str]
    passages: list[Passage]


class DraftText(Model):
    """Text of the statement being written. It has not been checked yet."""

    type: Literal["draft"] = "draft"
    text: str


class StatementChecked(Model):
    type: Literal["statement"] = "statement"
    statement: Statement


class StatementWithheld(Model):
    type: Literal["withheld"] = "withheld"
    withheld: WithheldStatement


class EvidenceMissing(Model):
    type: Literal["missing"] = "missing"
    text: str


class AnswerCompleted(Model):
    type: Literal["completed"] = "completed"
    answer: Answer


class AnswerFailed(Model):
    type: Literal["failed"] = "failed"
    code: str
    message: str


AnswerEvent = Annotated[
    PassagesFound
    | DraftText
    | StatementChecked
    | StatementWithheld
    | EvidenceMissing
    | AnswerCompleted
    | AnswerFailed,
    Field(discriminator="type"),
]
