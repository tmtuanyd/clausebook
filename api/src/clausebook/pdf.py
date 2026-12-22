"""Read a PDF: its text and the box of every word.

pypdfium2 wraps PDFium, the engine Chrome uses to show PDFs. The more common
PyMuPDF is AGPL, which this project avoids.
"""

import ctypes
import re
from collections import Counter
from dataclasses import dataclass

import pypdfium2
import pypdfium2.raw as pdfium

from clausebook.domain.document import DocumentText, PageText, Word

_SCALE = 10
"""Boxes are read in tenths of a point."""
_SOFT_HYPHEN = "\x02"
MIN_CHARS_PER_PAGE = 80


class UnreadablePdfError(Exception):
    """The file cannot be used. The message is written for the person who uploaded it."""


@dataclass(frozen=True, slots=True)
class _Line:
    text: str
    words: tuple[Word, ...]
    """Offsets are relative to the line until the page is assembled."""


@dataclass(frozen=True, slots=True)
class _RawPage:
    width: float
    height: float
    lines: list[_Line]


def read_pdf(data: bytes, max_pages: int) -> DocumentText:
    if not data.startswith(b"%PDF-"):
        raise UnreadablePdfError("This file is not a PDF.")
    try:
        pdf = pypdfium2.PdfDocument(data)
    except pypdfium2.PdfiumError as error:
        raise UnreadablePdfError(
            "This PDF could not be opened. It may be damaged or protected by a password."
        ) from error
    try:
        if len(pdf) > max_pages:
            raise UnreadablePdfError(
                f"This PDF has {len(pdf)} pages. The limit is {max_pages} pages."
            )
        raw_pages = [_read_page(pdf[index]) for index in range(len(pdf))]
    finally:
        pdf.close()

    characters = sum(len(line.text) for page in raw_pages for line in page.lines)
    if characters < MIN_CHARS_PER_PAGE * len(raw_pages):
        raise UnreadablePdfError(
            "This PDF has no readable text. It is probably a scan; use a PDF with selectable text."
        )
    return _assemble(raw_pages)


def _read_page(page: pypdfium2.PdfPage) -> _RawPage:
    width, height = page.get_size()
    text_page = page.get_textpage()
    try:
        lines = _read_lines(page, text_page, width, height)
    finally:
        text_page.close()
        page.close()
    return _RawPage(width, height, lines)


def _read_lines(
    page: pypdfium2.PdfPage, text_page: pypdfium2.PdfTextPage, width: float, height: float
) -> list[_Line]:
    lines: list[_Line] = []
    chars: list[str] = []
    words: list[Word] = []
    boxes: list[tuple[float, float, float, float]] = []
    word_start = 0

    def end_word() -> None:
        if boxes:
            words.append(
                Word(
                    word_start,
                    len(chars),
                    min(box[0] for box in boxes),
                    min(box[1] for box in boxes),
                    max(box[2] for box in boxes),
                    max(box[3] for box in boxes),
                )
            )
            boxes.clear()

    def end_line() -> None:
        end_word()
        lines.append(_Line("".join(chars).rstrip(), tuple(words)))
        chars.clear()
        words.clear()

    for index in range(text_page.count_chars()):
        code = pdfium.FPDFText_GetUnicode(text_page, index)
        char = chr(code) if 0 < code < 0x110000 else ""
        if char == "\n":
            end_line()
        elif char in ("", "\r", "\ufffe", "\uffff"):
            continue
        elif char.isspace() or char == "\xa0":
            end_word()
            if chars:  # Leading spaces carry layout, not meaning.
                chars.append(" ")
        else:
            if not boxes:
                word_start = len(chars)
            chars.append("-" if char == _SOFT_HYPHEN else char)
            boxes.append(_char_box(page, text_page, index, width, height))
    if chars:
        end_line()
    return lines


def _char_box(
    page: pypdfium2.PdfPage,
    text_page: pypdfium2.PdfTextPage,
    index: int,
    width: float,
    height: float,
) -> tuple[float, float, float, float]:
    """A character's box measured from the top left of the page as it is displayed.

    PDFium converts the corners, so rotated and cropped pages come out right.
    The loose box has the full height of the font, which gives even highlights.
    """
    box = pdfium.FS_RECTF()
    pdfium.FPDFText_GetLooseCharBox(text_page, index, ctypes.byref(box))
    x, y = ctypes.c_int(), ctypes.c_int()
    corners = []
    for page_x, page_y in ((box.left, box.top), (box.right, box.bottom)):
        pdfium.FPDF_PageToDevice(
            page, 0, 0, round(width * _SCALE), round(height * _SCALE), 0, page_x, page_y, x, y
        )
        corners.append((x.value / _SCALE, y.value / _SCALE))
    (x0, y0), (x1, y1) = corners
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def _assemble(raw_pages: list[_RawPage]) -> DocumentText:
    """Join lines into pages, leaving out page numbers and repeated footers.

    Without this a sentence that continues on the next page would have
    "Source: ACME INC, 10-K, 4/1/2019   12" in the middle of it.
    """
    repeated = _repeated_edges(raw_pages)
    pages: list[PageText] = []
    start = 0
    for number, raw in enumerate(raw_pages, start=1):
        text = ""
        words: list[Word] = []
        for index, line in enumerate(raw.lines):
            at_edge = index < 2 or index >= len(raw.lines) - 3
            if at_edge and (_is_page_number(line.text) or _shape(line.text) in repeated):
                continue
            if not line.text and (not text or text.endswith("\n\n")):
                continue
            offset = start + len(text)
            words.extend(
                Word(word.start + offset, word.end + offset, word.x0, word.y0, word.x1, word.y1)
                for word in line.words
            )
            text += line.text + "\n"
        text = text.rstrip("\n")
        pages.append(PageText(number, raw.width, raw.height, start, text, tuple(words)))
        start += len(text) + 1
    return DocumentText(tuple(pages))


def _repeated_edges(raw_pages: list[_RawPage]) -> set[str]:
    seen: Counter[str] = Counter()
    for page in raw_pages:
        edges = page.lines[:2] + page.lines[-3:]
        seen.update({_shape(line.text) for line in edges if len(line.text) > 5})
    return {shape for shape, count in seen.items() if count >= 3 and count > len(raw_pages) / 2}


def _shape(text: str) -> str:
    return re.sub(r"\d+", "#", text.strip().lower())


def _is_page_number(text: str) -> bool:
    return (
        re.fullmatch(r"[-–\s]*(?:page\s+)?\d{1,3}(?:\s+of\s+\d{1,3})?[-–\s]*", text, re.I)
        is not None
    )
