"""Turn what the model wrote into citations, or into a reason to withhold it."""

import re

import asyncpg

from clausebook.db import documents
from clausebook.domain.answer_parser import ParsedStatement, QuotedText
from clausebook.domain.clauses import clause_at
from clausebook.domain.document import highlight
from clausebook.domain.models import (
    Citation,
    PageHighlight,
    Passage,
    Statement,
    WithheldReason,
    WithheldStatement,
)
from clausebook.domain.verification import Source, find_quote, is_too_short, unsupported_figures


async def check_statement(
    pool: asyncpg.Pool, parsed: ParsedStatement, labelled: dict[str, Passage]
) -> Statement | WithheldStatement:
    """Keep a statement only if at least one of its quotes is really in the source."""
    citations: list[Citation] = []
    for quote in parsed.quotes:
        citation = await _cite(pool, quote, labelled)
        if citation is not None and citation not in citations:
            citations.append(citation)
    if not citations:
        return WithheldStatement(
            text=parsed.text,
            reason=_reason(parsed),
            attempted_quotes=[quote.text for quote in parsed.quotes],
        )
    verified = {citation.quote for citation in citations}
    support = [*verified, *(f"{c.document_title} {c.clause}" for c in citations)]
    return Statement(
        text=parsed.text,
        citations=citations,
        unsupported_figures=unsupported_figures(parsed.text, support),
        removed_quotes=max(0, len(parsed.quotes) - len(citations)),
    )


async def _cite(
    pool: asyncpg.Pool, quote: QuotedText, labelled: dict[str, Passage]
) -> Citation | None:
    by_id = {passage.chunk_id: passage for passage in labelled.values()}
    sources = [Source(p.chunk_id, p.start, p.text) for p in by_id.values()]
    cited = labelled.get(quote.passage or "")
    matches = find_quote(quote.text, cited.chunk_id if cited else None, sources)
    if not matches:
        return None
    passage = by_id[matches[0].chunk_id]
    start, end = matches[0].start, matches[-1].end
    pages = await documents.pages_between(pool, passage.document_id, start, end)
    highlights: dict[int, PageHighlight] = {}
    for match in matches:
        for found in highlight(pages, match.start, match.end):
            earlier = highlights.get(found.page)
            rects = [*earlier.rects, *found.rects] if earlier else found.rects
            highlights[found.page] = PageHighlight(page=found.page, rects=rects)
    if not highlights:
        return None
    words = " … ".join(
        re.sub(r"\s+", " ", passage.text[m.start - passage.start : m.end - passage.start])
        for m in matches
    )
    return Citation(
        document_id=passage.document_id,
        document_title=passage.document_title,
        clause=clause_at(passage.clause, passage.text, start - passage.start),
        page=min(highlights),
        quote=words,
        start=start,
        end=end,
        highlights=[highlights[page] for page in sorted(highlights)],
    )


def _reason(parsed: ParsedStatement) -> WithheldReason:
    if not parsed.quotes:
        return "no_quote"
    if all(is_too_short(quote.text) for quote in parsed.quotes):
        return "quote_too_short"
    return "quote_not_found"
