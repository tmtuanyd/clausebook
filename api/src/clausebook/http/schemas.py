"""Request and response bodies that exist only at the HTTP boundary."""

from datetime import datetime
from typing import Annotated

from pydantic import Field, RootModel, StringConstraints

from clausebook.domain.models import AnswerEvent, Model, PageHighlight, Passage
from clausebook.services.review import Decision, DecisionStatus, ReviewCell

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=4, max_length=400)
]
Scope = Annotated[list[Annotated[str, StringConstraints(max_length=64)]], Field(max_length=30)]


class AnswerEventMessage(RootModel[AnswerEvent]):
    """The `data` of one server-sent event. Named so that the TypeScript client gets the union."""


class AskRequest(Model):
    question: QuestionText
    scope: Scope = Field(default=[], description="Contracts to search. Empty means all.")


class SearchResponse(Model):
    searched: list[str]
    passages: list[Passage]


class Contract(Model):
    id: str
    title: str
    kind: str
    page_count: int
    clause_count: int
    expires_at: datetime | None = Field(description="Set for uploads, which only you can see.")


class ClauseSummary(Model):
    id: str
    heading: str
    page: int
    start: int
    end: int


class PassageHighlights(Model):
    highlights: list[PageHighlight]


class ReviewColumnInfo(Model):
    key: str
    label: str
    question: str


class ReviewTable(Model):
    columns: list[ReviewColumnInfo]
    contracts: list[Contract]
    cells: list[ReviewCell]
    decisions: list[Decision]


class DecisionRequest(Model):
    status: DecisionStatus
    value: Annotated[
        str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ] = None
    expected_version: int = Field(ge=0)


class Capabilities(Model):
    answers: bool = Field(description="False if no model is connected.")
    model: str | None
    questions_left: int
    max_upload_bytes: int
    max_upload_pages: int
    max_uploads: int
    upload_lifetime_hours: int


class Health(Model):
    status: str
    contracts: int
