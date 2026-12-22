"""The text of a PDF with the position of every word.

One coordinate system is used everywhere: a character offset into the whole
document. Clauses, quotes and expert labels are all ranges of offsets, and
only this module turns a range into places on a page.
"""

from bisect import bisect_right
from dataclasses import dataclass

from clausebook.domain.models import PageHighlight, Rect


@dataclass(frozen=True, slots=True)
class Word:
    """A word's character range in the document and its box in page points."""

    start: int
    end: int
    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True, slots=True)
class PageText:
    number: int
    width: float
    height: float
    start: int
    """Offset of the page's first character in the document."""
    text: str
    words: tuple[Word, ...]

    @property
    def end(self) -> int:
        return self.start + len(self.text)


@dataclass(frozen=True, slots=True)
class DocumentText:
    pages: tuple[PageText, ...]

    @property
    def text(self) -> str:
        """The whole document. Pages are joined by a newline, which `start` accounts for."""
        return "\n".join(page.text for page in self.pages)

    def page_at(self, offset: int) -> int:
        starts = [page.start for page in self.pages]
        return self.pages[max(0, bisect_right(starts, offset) - 1)].number


def highlight(pages: tuple[PageText, ...], start: int, end: int) -> list[PageHighlight]:
    """Turn a character range into one rectangle per line of text, page by page."""
    highlights = []
    for page in pages:
        if page.end <= start or page.start >= end:
            continue
        words = [word for word in page.words if word.start < end and word.end > start]
        rects = [
            Rect(
                x=round(line[0].x0 / page.width, 5),
                y=round(min(word.y0 for word in line) / page.height, 5),
                width=round((line[-1].x1 - line[0].x0) / page.width, 5),
                height=round(
                    (max(word.y1 for word in line) - min(word.y0 for word in line)) / page.height, 5
                ),
            )
            for line in _lines(words)
        ]
        if rects:
            highlights.append(PageHighlight(page=page.number, rects=rects))
    return highlights


def _lines(words: list[Word]) -> list[list[Word]]:
    """Group consecutive words that overlap vertically and run left to right."""
    lines: list[list[Word]] = []
    for word in words:
        if lines:
            previous = lines[-1][-1]
            overlap = min(previous.y1, word.y1) - max(previous.y0, word.y0)
            shorter = min(previous.y1 - previous.y0, word.y1 - word.y0)
            if overlap > shorter * 0.5 and word.x0 >= previous.x0:
                lines[-1].append(word)
                continue
        lines.append([word])
    return lines
