"""Measure whole answers: the same questions, the same model, two search configurations.

What is checked by program:
- quotes: how many of the statements the model wrote have a quote that is in the source
- citations: does the answer cite the passage that the experts marked
- refusals: does the app decline when the experts found nothing

What a second model judges: does the answer agree with the experts' passage.
"""

import asyncio
import random
import re
import statistics
from collections.abc import Sequence
from typing import Any

from clausebook.domain.models import Answer, AnswerCompleted, AnswerFailed
from clausebook.llm.base import LanguageModel, TextPiece
from clausebook.services.answering import AnsweringService
from clausebook.services.retrieval import DEFAULT, SearchConfig
from evals.dataset import Question
from evals.retrieval import CONFIGS

ANSWERABLE = 24
UNANSWERABLE = 12
_SEED = 7
_PARALLEL = 3

# Topics where "the experts marked nothing" reliably means that the contract has no such
# clause. For others, such as ownership of inventions, a lawyer could argue either way.
_CLEARLY_ABSENT = (
    "Insurance",
    "Audit Rights",
    "Non-Compete",
    "Liquidated Damages",
    "Most Favored Nation",
    "No-Solicit Of Employees",
    "Renewal Term",
    "Minimum Commitment",
)

_JUDGE_SYSTEM = """\
You grade answers about contracts. For each item you get a question, the passages that lawyers \
marked as relevant in the contract, and an answer. Grade only against the lawyers' passages.

correct: answers the question, and agrees with the passages
partial: agrees, but leaves out something the question asked for that the passages contain
wrong: contradicts the passages, or does not answer although the passages contain the answer

Extra correct detail is not a fault. Reply with one line per item and nothing else:
<grade item="1">correct</grade> one short reason"""


def choose(questions: Sequence[Question]) -> list[Question]:
    """A fixed random sample of the held-out contracts, spread evenly over the topics."""
    shuffled = random.Random(_SEED).sample(list(questions), len(questions))
    held_out = [question for question in shuffled if question.split == "test"]
    answerable = _spread([q for q in held_out if q.spans], ANSWERABLE)
    absent = [q for q in held_out if not q.spans and q.topic in _CLEARLY_ABSENT]
    return answerable + _spread(absent, UNANSWERABLE)


def _spread(questions: list[Question], count: int) -> list[Question]:
    chosen: list[Question] = []
    while len(chosen) < count:
        topics: set[str] = set()
        for question in questions:
            same = any(
                (q.document_id, q.topic) == (question.document_id, question.topic) for q in chosen
            )
            if question.topic not in topics and not same and len(chosen) < count:
                topics.add(question.topic)
                chosen.append(question)
        if not topics:
            break
    return chosen


async def evaluate(
    answering: AnsweringService, judge: LanguageModel, questions: Sequence[Question]
) -> dict[str, Any]:
    chosen = choose(questions)
    configs = []
    for config in (CONFIGS[0], DEFAULT):
        slots = asyncio.Semaphore(_PARALLEL)

        async def run(
            question: Question,
            config: SearchConfig = config,
            slots: asyncio.Semaphore = slots,
        ) -> Answer:
            async with slots:
                return await _answer(answering, question, config)

        answers = await asyncio.gather(*(run(question) for question in chosen))
        grades = await _judge(judge, chosen, answers)
        rows = [_row(q, a, g) for q, a, g in zip(chosen, answers, grades, strict=True)]
        summary = _summarise(rows, answers)
        print(config.name, summary)
        configs.append(
            {
                "name": config.name,
                "used_by_app": config == DEFAULT,
                "summary": summary,
                "questions": rows,
            }
        )
    return {
        "model": answers[0].model,
        "judge": judge.name,
        "answerable": sum(bool(question.spans) for question in chosen),
        "unanswerable": sum(not question.spans for question in chosen),
        "configs": configs,
    }


async def _answer(answering: AnsweringService, question: Question, config: SearchConfig) -> Answer:
    limit = 8 if config != DEFAULT else None
    prepared = await answering.prepare(None, question.text, config=config, limit=limit)
    async for event in answering.stream(prepared):
        if isinstance(event, AnswerCompleted):
            return event.answer
        if isinstance(event, AnswerFailed):
            raise RuntimeError(f"{question.id}: {event.message}")
    raise RuntimeError(f"{question.id}: the stream ended without an answer")


async def _judge(
    judge: LanguageModel, questions: Sequence[Question], answers: Sequence[Answer]
) -> list[tuple[str, str] | None]:
    """Grade the answerable questions, twelve to a call. Refusals are graded as well."""
    grades: list[tuple[str, str] | None] = [None] * len(questions)
    items = [index for index, question in enumerate(questions) if question.spans]
    for batch in (items[start : start + 12] for start in range(0, len(items), 12)):
        prompt = "\n\n".join(
            f'<item number="{number}">\nQuestion: {questions[index].text}\n'
            f"Lawyers' passages: {' [...] '.join(questions[index].expert_text)}\n"
            f"Answer: {_plain(answers[index])}\n</item>"
            for number, index in enumerate(batch, start=1)
        )
        pieces = [p.text async for p in judge.generate(_JUDGE_SYSTEM, prompt)
                  if isinstance(p, TextPiece)]  # fmt: skip
        found = re.findall(
            r'<grade item="(\d+)">(correct|partial|wrong)</grade>\s*(.*)', "".join(pieces)
        )
        if len(found) != len(batch):
            raise RuntimeError(f"the judge graded {len(found)} of {len(batch)} answers")
        for number, grade, reason in found:
            grades[batch[int(number) - 1]] = (grade, reason.strip())
    return grades


def _plain(answer: Answer) -> str:
    text = " ".join(statement.text for statement in answer.statements)
    return f"{text} {answer.missing or ''}".strip()


def _row(question: Question, answer: Answer, grade: tuple[str, str] | None) -> dict[str, Any]:
    cites_experts = any(
        citation.document_id == question.document_id
        and citation.start < span.end
        and citation.end > span.start
        for statement in answer.statements
        for citation in statement.citations
        for span in question.spans
    )
    return {
        "question": question.text,
        "topic": question.topic,
        "document_id": question.document_id,
        "answerable": bool(question.spans),
        "answer": _plain(answer),
        "refused": not answer.statements,
        "cites_expert_passage": cites_experts if question.spans else None,
        "grade": grade[0] if grade else None,
        "grade_reason": grade[1] if grade else None,
        "statements": len(answer.statements),
        "withheld": len(answer.withheld),
        "first_statement_ms": answer.timing.first_statement_ms,
        "total_ms": answer.timing.total_ms,
        "cost_usd": answer.usage.cost_usd,
    }


def _summarise(rows: list[dict[str, Any]], answers: Sequence[Answer]) -> dict[str, Any]:
    answerable = [row for row in rows if row["answerable"]]
    unanswerable = [row for row in rows if not row["answerable"]]
    written = sum(row["statements"] + row["withheld"] for row in rows)
    first = [row["first_statement_ms"] for row in rows if row["first_statement_ms"]]
    return {
        "correct": _count(row["grade"] == "correct" for row in answerable),
        "partial": _count(row["grade"] == "partial" for row in answerable),
        "wrong": _count(row["grade"] == "wrong" for row in answerable),
        "cites_expert_passage": _count(row["cites_expert_passage"] for row in answerable),
        "refused_unanswerable": _count(row["refused"] for row in unanswerable),
        "refused_answerable": _count(row["refused"] for row in answerable),
        "statements_written": written,
        "statements_withheld": sum(row["withheld"] for row in rows),
        "first_statement_ms_p50": round(statistics.median(first)),
        "total_ms_p50": round(statistics.median(row["total_ms"] for row in rows)),
        "total_ms_p95": round(statistics.quantiles([r["total_ms"] for r in rows], n=20)[-1]),
        "cost_usd_mean": round(statistics.mean(a.usage.cost_usd for a in answers), 4),
        "input_tokens_mean": round(statistics.mean(a.usage.input_tokens for a in answers)),
    }


def _count(values: Any) -> int:  # noqa: ANN401 - any iterable of truth values
    return sum(bool(value) for value in values)
