"""Check that a quote really is in the source, and find where.

The model is asked to copy words from the passages it was given. This module
does not trust that it did. A quote counts only if its letters and digits
appear in the same order, without gaps, in one of those passages.

Spaces, line breaks, letter case and most punctuation are ignored, because PDF
text differs from typed text in exactly those ways ("14t h day", curly quotes).
Words and numbers are never ignored, and there is no "close enough" score: a
quote with one changed word fails.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

MIN_QUOTE_LETTERS = 12
"""Shorter quotes ("the Agreement") appear everywhere and prove nothing."""

_ELLIPSIS = re.compile(r"\s*(?:\[\s*)?(?:\.\s?\.\s?\.+|…)(?:\s*\])?\s*")
_FIGURE = re.compile(r"(\d+(?:[.,]\d+)*)(?:\s*(thousand|million|billion)\b)?", re.IGNORECASE)
_SCALES = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}


@dataclass(frozen=True, slots=True)
class Source:
    """A retrieved passage: `text` starts at offset `start` of its document."""

    chunk_id: str
    start: int
    text: str


@dataclass(frozen=True, slots=True)
class Match:
    chunk_id: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class _Folded:
    text: str
    offsets: tuple[int, ...]
    """For each folded character, its position in the original text."""


def fold(text: str) -> _Folded:
    """Keep letters and digits in lower case, and remember where each one came from."""
    kept: list[str] = []
    offsets: list[int] = []
    for index, char in enumerate(text):
        inside_number = (
            char == "."
            and 0 < index < len(text) - 1
            and text[index - 1].isdigit()
            and text[index + 1].isdigit()
        )
        if not (char.isalnum() or char in "$%€£" or inside_number):
            continue
        for part in unicodedata.normalize("NFKC", char).lower():
            kept.append(part)
            offsets.append(index)
    return _Folded("".join(kept), tuple(offsets))


def find_quote(quote: str, cited: str | None, sources: Sequence[Source]) -> list[Match]:
    """Return the ranges the quote covers, or an empty list if it is not there.

    An ellipsis splits a quote into parts, which must all be in one passage and
    in order. The cited passage is tried first; the others are tried as well,
    because a true quote with the wrong label is still a true quote.
    """
    parts = [part for part in _ELLIPSIS.split(quote) if part.strip()]
    folded = [fold(part).text for part in parts]
    if sum(len(part) for part in folded) < MIN_QUOTE_LETTERS or not all(folded):
        return []
    for source in sorted(sources, key=lambda source: source.chunk_id != cited):
        matches = _find_in_order(folded, source)
        if matches:
            return matches
    return []


def is_too_short(quote: str) -> bool:
    return len(fold(quote).text) < MIN_QUOTE_LETTERS


def _find_in_order(parts: Sequence[str], source: Source) -> list[Match]:
    haystack = fold(source.text)
    matches = []
    position = 0
    for part in parts:
        found = _find_at_word_edges(haystack, part, source.text, position)
        if found is None:
            return []
        position = found + len(part)
        matches.append(
            Match(
                chunk_id=source.chunk_id,
                start=source.start + haystack.offsets[found],
                end=source.start + haystack.offsets[position - 1] + 1,
            )
        )
    return matches


def _find_at_word_edges(haystack: _Folded, part: str, text: str, position: int) -> int | None:
    """Find `part` where it does not start or end in the middle of a word or number.

    Without this, "able to terminate" would match "unable to terminate", and a made-up
    "liability is capped at $1" would match "$1,000,000".
    """
    while (found := haystack.text.find(part, position)) != -1:
        first = haystack.offsets[found]
        last = haystack.offsets[found + len(part) - 1]
        # A number goes on after a comma or a point, a word does not.
        before = text[:first].rstrip(",." if text[first].isdigit() else "")[-1:]
        after = text[last + 1 :].lstrip(",." if text[last].isdigit() else "")[:1]
        if not _joined(before, text[first]) and not _joined(text[last], after):
            return found
        position = found + 1
    return None


def _joined(left: str, right: str) -> bool:
    """Whether two neighbouring characters belong to one word or one number."""
    return (left.isalpha() and right.isalpha()) or (left.isdigit() and right.isdigit())


def unsupported_figures(statement: str, quotes: Sequence[str]) -> list[str]:
    """Numbers in a statement that none of its quotes contain.

    A quote being real does not prove that the statement follows from it. A wrong
    number is the most damaging case and the easiest to detect, so it is flagged.
    """
    available = {value for quote in quotes for _, value in _figures(quote)}
    missing = [figure for figure, value in _figures(statement) if value not in available]
    return list(dict.fromkeys(missing))


def _figures(text: str) -> list[tuple[str, Decimal]]:
    """Each number as written, with its value, so that $12 million equals $12,000,000."""
    return [
        (match[0], Decimal(match[1].replace(",", "")) * _SCALES.get((match[2] or "").lower(), 1))
        for match in _FIGURE.finditer(text)
        if match[1].count(".") <= 1  # "1.2.3" is a clause number, not a quantity.
    ]
