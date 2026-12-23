"""Record real answers, which the web app shows when no model is connected.

Everything stored here was written by the model and passed the same checks as a
live answer. Nothing is edited by hand.
"""

import json
from pathlib import Path

from clausebook.db import documents
from clausebook.domain.models import AnswerCompleted, AnswerFailed
from clausebook.http.routes.contracts import contract_of
from clausebook.http.routes.review import column_infos
from clausebook.services.answering import AnsweringService
from clausebook.services.ingestion import load_manifest
from clausebook.services.review import ReviewService, store_cells

QUESTIONS = {
    "calm-insurance": "What insurance does the Calm agreement require, and who pays for it?",
    "fonterra-liability": "What is the liability cap between Premier Nutrition and Fonterra, "
    "and what falls outside it?",
    "automatic-renewal": "Which contracts renew automatically, and how do you stop them?",
    "bluefly-exit": "How can Bluefly end its hosting agreement with IBM early?",
    "netgear-staar-termination": "Compare how the NETGEAR and STAAR contracts can be terminated.",
    "stamps-com-exclusivity": "What exclusivity does Stamps.com get from Intuit?",
    "medalist-liability": "Is Gunston's liability capped under the Medalist consulting agreement?",
    "outside-us-law": "Which contracts are governed by the law of a country outside the "
    "United States?",
}


async def record_answers(answering: AnsweringService, data_dir: Path, only: str | None) -> None:
    path = data_dir / "recorded" / "answers.json"
    recorded = json.loads(path.read_text()) if path.exists() else {}
    for slug, question in QUESTIONS.items():
        if only and slug != only:
            continue
        prepared = await answering.prepare(None, question)
        async for event in answering.stream(prepared):
            if isinstance(event, AnswerFailed):
                raise RuntimeError(event.message)
            if isinstance(event, AnswerCompleted):
                answer = event.answer.model_copy(update={"id": slug, "origin": "recorded"})
                recorded[slug] = answer.model_dump(mode="json")
                print(f"\n{question}")
                for statement in answer.statements:
                    print(" +", statement.text, statement.unsupported_figures or "")
                print(" ?", answer.missing, "| withheld", len(answer.withheld))
        ordered = {slug: recorded[slug] for slug in QUESTIONS if slug in recorded}
        path.write_text(json.dumps(ordered, indent=1, ensure_ascii=False) + "\n")


async def record_review(review: ReviewService, data_dir: Path) -> None:
    path = data_dir / "recorded" / "review.json"
    cells = json.loads(path.read_text()) if path.exists() else []
    done = {cell["document_id"] for cell in cells}
    for document in load_manifest(data_dir):
        if document.id in done:
            continue
        row, usage = await review.read_contract(None, document.id)
        cells.extend(cell.model_dump(mode="json") for cell in row)
        path.write_text(json.dumps(cells, indent=1, ensure_ascii=False) + "\n")
        await store_cells(review.pool, row)
        states = [cell.state for cell in row]
        print(f"{document.id}: {states.count('found')} found, "
              f"{states.count('unverified')} unverified, ${usage.cost_usd}")  # fmt: skip
    await record_table_frame(review, data_dir)


async def record_table_frame(review: ReviewService, data_dir: Path) -> None:
    """The columns and rows of the table, so that the web app can show it without the API."""
    contracts = [contract_of(row) for row in await documents.list_visible(review.pool, None)]
    frame = {
        "columns": [column.model_dump() for column in column_infos()],
        "contracts": [contract.model_dump(mode="json") for contract in contracts],
    }
    path = data_dir / "recorded" / "table.json"
    path.write_text(json.dumps(frame, indent=1, ensure_ascii=False) + "\n")
