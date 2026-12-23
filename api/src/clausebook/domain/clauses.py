"""Split a contract into passages along its own structure.

Contracts are numbered, so a passage can be "12.3 Limitation of Liability"
instead of "characters 4,000 to 5,000". The splitter works in two steps:

1. `_blocks` starts a new block at every heading or clause number.
2. `split_clauses` joins small neighbours inside one section and cuts blocks
   that are too long at a sentence end.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

TARGET_CHARS = 1100
"""Neighbouring sub-clauses are joined until a passage reaches this size."""
MAX_CHARS = 1700
"""About 420 tokens, which leaves room for the heading in the 512-token embedding model."""
MIN_CHARS = 180
"""A shorter block, such as a heading alone on its line, is joined to the next one."""

_NUMBER_WORDS = "ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN|ELEVEN|TWELVE"
_ARTICLE = re.compile(
    r"^(?i:ARTICLE|SECTION|EXHIBIT|SCHEDULE|ATTACHMENT|APPENDIX|ANNEX)\s+"
    rf"(?:[IVXLC]+|\d{{1,2}}|[A-Z]|(?i:{_NUMBER_WORDS}))\s*(?:$|[.:–-]?\s*[A-Z\"“(])"
)
_DECIMAL = re.compile(r"^(?:Section\s+)?(\d{1,2}(?:\.\s?\d{1,2})+)\.?\s+\S", re.IGNORECASE)
_NUMBER = re.compile(r"^(\d{1,2})\s?[.)]\s*(?=[A-Z\"“])")
_LETTER = re.compile(r"^(?:\(([a-z]{1,4}|[A-Z]|\d{1,2})\)|([A-Z]|[a-z])\.)\s+\S")
_TITLE = re.compile(
    r"^(?P<number>(?i:Section|Article|Exhibit|Schedule|Attachment|Appendix|Annex)\s+\w+\.?"
    r"|\d{1,2}(?:\.\s?\d{1,2})*\s?[.)]?|\([A-Za-z\d]{1,4}\)|[A-Za-z]\.(?=\s))?\s*"
    r"(?P<name>[A-Z][^.:;]{2,70}?(?=[.:;]|\s-|$))?"
)
_CONTENTS_LINE = re.compile(r"(?:\.\s?){5,}\s*\d*\s*$")
_SENTENCE_END = re.compile(r"[.;:]\s+")


@dataclass(frozen=True, slots=True)
class Clause:
    heading: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class _Block:
    level: int
    heading: str
    start: int
    end: int


def split_clauses(text: str) -> list[Clause]:
    """Return passages that cover the text in order, without overlaps."""
    clauses: list[Clause] = []
    pending: _Block | None = None
    for block in _blocks(text):
        if pending is None:
            pending = block
        elif _belongs_together(pending, block):
            pending = _Block(
                pending.level, pending.heading or block.heading, pending.start, block.end
            )
        else:
            clauses.extend(_cut(text, pending))
            pending = block
    if pending is not None:
        clauses.extend(_cut(text, pending))
    return clauses


def clause_at(heading: str, text: str, offset: int) -> str:
    """The heading over one position in a passage.

    A passage can join "3.3 Termination for Cause" and "3.4 Termination for
    Convenience" and is named after the first. A quote from the second must not
    be shown under the name of the first.
    """
    path = {_part_level(part): part for part in heading.split(" / ")} if heading else {}
    blocks = [block for block in _blocks(text, path) if block.start <= offset]
    return blocks[-1].heading if blocks else heading


def _part_level(part: str) -> int:
    if re.match(r"(?:Section )?\d{1,2}\.\s?\d", part):
        return 2
    return 3 if re.match(r"\(|[A-Za-z](?:\.|$)", part) else 1


def split_fixed(text: str, size: int = 1000, overlap: int = 200) -> list[Clause]:
    """The usual fixed-length windows. Kept only as the baseline for the evals."""
    windows = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            space = text.rfind(" ", start + size // 2, end)
            end = space if space > 0 else end
        if text[start:end].strip():
            windows.append(Clause("", start, end))
        if end == len(text):
            break
        start = end - overlap
    return windows


def _belongs_together(current: _Block, following: _Block) -> bool:
    joined = following.end - current.start
    if joined > MAX_CHARS:
        return False
    if current.end - current.start < MIN_CHARS:
        return True
    return following.level > 1 and joined <= TARGET_CHARS


def _blocks(text: str, above: dict[int, str] | None = None) -> Iterator[_Block]:
    """Yield one block per heading or numbered clause, with the headings above it."""
    path = dict(above or {})
    level, heading, start = 1, " / ".join(path.values()), 0
    offset = 0
    previous = ""
    for line in text.split("\n"):
        stripped = line.strip()
        found = None if _CONTENTS_LINE.search(stripped) else _heading_level(stripped, previous)
        if found is not None:
            title = _title(stripped)
            names_the_article = (
                found == 1
                and 1 in path
                and _ARTICLE.match(previous)
                and not _ARTICLE.match(stripped)
            )
            if names_the_article:  # "ARTICLE III" and its name on the next line.
                path[1] = f"{path[1]} {title}"
                heading = path[1]
            else:
                if offset > start and text[start:offset].strip():
                    yield _Block(level, heading, start, offset)
                start, level = offset, found
                path = {key: value for key, value in path.items() if key < found}
                if title:
                    path[found] = title
                heading = " / ".join(path.values())
        previous = stripped or previous
        offset += len(line) + 1
    if text[start:].strip():
        yield _Block(level, heading, start, len(text))


def _heading_level(line: str, previous: str) -> int | None:
    if not line:
        return None
    if _DECIMAL.match(line):
        return 2
    if _ARTICLE.match(line) and len(line) < 100:
        return 1
    if _NUMBER.match(line):
        return 1
    if _LETTER.match(line):
        return 3
    if _is_capitals(line) and _is_short_heading(line) and not _continues(previous):
        return 1
    return None


def _is_capitals(line: str) -> bool:
    letters = [char for char in line if char.isalpha()]
    return len(letters) >= 6 and all(char.isupper() for char in letters)


def _is_short_heading(line: str) -> bool:
    return len(line) <= 60 and len(line.split()) <= 7 and line[0].isalpha() and line[-1] not in ",;"


def _continues(previous: str) -> bool:
    """True if the line before is a sentence in capitals that has not ended."""
    return _is_capitals(previous) and len(previous) > 45 and previous[-1] not in ".:"


def _title(line: str) -> str:
    """The number and name of a clause, without the sentence that may follow it."""
    match = _TITLE.match(line)
    if match is None:
        return ""
    number, name = match["number"] or "", match["name"] or ""
    if len(name.split()) > 9:
        name = ""
    if _is_capitals(name):
        name = name.capitalize()
    return re.sub(r"\s+", " ", f"{number} {name}").strip(" .:;-")


def _cut(text: str, block: _Block) -> Iterator[Clause]:
    start = block.start
    while block.end - start > MAX_CHARS:
        window = text[start : start + MAX_CHARS]
        ends = [match.end() for match in _SENTENCE_END.finditer(window) if match.end() > 500]
        cut = ends[-1] if ends else max(window.rfind(" "), 500)
        yield Clause(block.heading, start, start + cut)
        start += cut
    if text[start : block.end].strip():
        yield Clause(block.heading, start, block.end)
