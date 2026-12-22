"""Questions with known answers, built from the expert labels of the CUAD dataset.

CUAD's lawyers marked where each contract deals with topics such as governing
law. For every topic that this project uses:

- if the contract has a marked passage, the question is answerable and the
  passage is the ground truth;
- if the experts marked nothing, the question is unanswerable, and the right
  behaviour is to say that the contract does not cover it.

The wording of the questions is ours: one phrased as a lawyer would, one plain.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import asyncpg

from clausebook.domain.verification import Source, find_quote, fold

Split = Literal["dev", "test"]

TOPICS: dict[str, tuple[str, str]] = {
    "Governing Law": (
        "What law governs the {title}?",
        "Which state's or country's law applies to the {title}?",
    ),
    "Expiration Date": (
        "What is the initial term of the {title}?",
        "When does the {title} end?",
    ),
    "Renewal Term": (
        "What are the renewal terms of the {title}?",
        "Does the {title} continue automatically after the first period?",
    ),
    "Notice Period To Terminate Renewal": (
        "What notice is required to prevent renewal of the {title}?",
        "How early must a party say it does not want to extend the {title}?",
    ),
    "Termination For Convenience": (
        "Can a party terminate the {title} for convenience?",
        "Can either side walk away from the {title} without giving a reason?",
    ),
    "Cap On Liability": (
        "What is the limitation of liability in the {title}?",
        "How much can one party be made to pay the other under the {title}?",
    ),
    "Anti-Assignment": (
        "Is consent required to assign the {title}?",
        "Can a party hand the {title} over to another company?",
    ),
    "Change Of Control": (
        "What happens on a change of control under the {title}?",
        "What if one of the companies in the {title} is bought by someone else?",
    ),
    "Audit Rights": (
        "What audit rights does the {title} grant?",
        "Can a party inspect the other's books and records under the {title}?",
    ),
    "Insurance": (
        "What insurance must be maintained under the {title}?",
        "Does anyone have to carry insurance under the {title}?",
    ),
    "Non-Compete": (
        "Does the {title} contain a non-compete?",
        "Is a party stopped from working with competitors by the {title}?",
    ),
    "Exclusivity": (
        "What exclusivity does the {title} provide?",
        "Does the {title} make one party the only supplier, seller or partner?",
    ),
    "Minimum Commitment": (
        "What is the minimum purchase or volume commitment in the {title}?",
        "Is there a least amount that must be bought or paid under the {title}?",
    ),
    "Warranty Duration": (
        "What is the warranty period in the {title}?",
        "How long are the goods or services guaranteed under the {title}?",
    ),
    "Liquidated Damages": (
        "Does the {title} provide for liquidated damages?",
        "Is a fixed penalty payable if the {title} is broken or ended early?",
    ),
    "Ip Ownership Assignment": (
        "Who owns intellectual property created under the {title}?",
        "Does one party have to hand over rights in its inventions under the {title}?",
    ),
    "No-Solicit Of Employees": (
        "Does the {title} restrict soliciting employees?",
        "Can a party hire away the other's staff under the {title}?",
    ),
    "Most Favored Nation": (
        "Does the {title} contain a most favored nation clause?",
        "Must a party be offered the best price given to anyone else under the {title}?",
    ),
}

ACROSS_ALL: dict[str, str] = {
    "Governing Law": "Which law governs each contract?",
    "Renewal Term": "Which contracts renew automatically?",
    "Termination For Convenience": "Which contracts can be ended without a reason?",
    "Cap On Liability": "Which contracts limit liability, and to what amount?",
    "Anti-Assignment": "Which contracts can be assigned without consent?",
    "Audit Rights": "Which contracts let a party inspect the other's records?",
    "Insurance": "Which contracts require insurance?",
    "Non-Compete": "Which contracts stop a party from competing?",
    "Exclusivity": "Which contracts give one party exclusive rights?",
    "Minimum Commitment": "Which contracts set a minimum purchase?",
}
"""Questions about the whole collection, where every contract with a label counts."""


@dataclass(frozen=True, slots=True)
class Span:
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    document_id: str
    topic: str
    text: str
    split: Split
    spans: tuple[Span, ...]
    """Where the experts marked the answer. Empty for an unanswerable question."""
    expert_text: tuple[str, ...]


async def load_questions(pool: asyncpg.Pool, data_dir: Path) -> list[Question]:
    labels = json.loads((data_dir / "evals" / "cuad-labels.json").read_text())
    titles = {
        row["id"]: row["title"]
        for row in await pool.fetch("SELECT id, title FROM documents WHERE owner IS NULL")
    }
    questions = []
    for position, document_id in enumerate(sorted(labels)):
        text = "\n".join(
            row["text"]
            for row in await pool.fetch(
                "SELECT text FROM pages WHERE document_id = $1 ORDER BY number", document_id
            )
        )
        # Choices are made on 8 contracts and reported on the other 12.
        split: Split = "dev" if position % 5 in (0, 2) else "test"
        for topic, phrasings in TOPICS.items():
            marked: list[str] = labels[document_id].get(topic, [])
            spans = tuple(span for label in marked if (span := locate(label, text)))
            if marked and not spans:
                print(f"  not located, skipped: {document_id} / {topic}")
                continue
            for style, phrasing in zip(("legal", "plain"), phrasings, strict=True):
                questions.append(
                    Question(
                        id=f"{document_id}/{topic.lower().replace(' ', '-')}/{style}",
                        document_id=document_id,
                        topic=topic,
                        text=phrasing.format(title=titles[document_id]),
                        split=split,
                        spans=spans,
                        expert_text=tuple(marked),
                    )
                )
    return questions


def locate(label: str, text: str) -> Span | None:
    """Find an expert label in our own text of the same PDF.

    CUAD's text keeps page footers that ours leaves out, so a label that runs
    over a page break is found by its beginning and its end.
    """
    document = [Source("", 0, text)]
    if matches := find_quote(label, None, document):
        return Span(matches[0].start, matches[-1].end)
    if len(fold(label).text) < 60:
        return None
    third = len(label) // 3
    first = find_quote(label[: max(60, third)], None, document)
    last = find_quote(label[-max(60, third) :], None, document)
    if first and last and 0 < last[0].end - first[0].start < len(label) * 2:
        return Span(first[0].start, last[0].end)
    return Span(first[0].start, first[0].end) if first else None
