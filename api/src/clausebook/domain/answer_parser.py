"""Read the model's output while it is still arriving.

The model writes a small, fixed markup:

    <statement>Text. <quote passage="P2">exact words</quote></statement>
    <missing>What the passages do not say.</missing>

Both tags may carry about="column", which the review table uses to tell cells apart.

`AnswerParser.feed` accepts text in pieces of any size and returns what has
become certain: draft text to show at once, and a complete statement as soon
as its closing tag arrives. Text outside the markup is dropped. That is a
safety property: if a document talks the model into writing something else, it
has no way to reach the reader.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

_TAG = re.compile(r"<(/?)(statement|quote|missing)(?:\s+(?:passage|about)=\"([^\"]{0,40})\")?\s*>")
_LONGEST_TAG = 70


@dataclass(frozen=True, slots=True)
class Draft:
    text: str


@dataclass(frozen=True, slots=True)
class QuotedText:
    passage: str | None
    text: str


@dataclass(frozen=True, slots=True)
class ParsedStatement:
    text: str
    quotes: tuple[QuotedText, ...]
    about: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedMissing:
    text: str
    about: str | None = None


Parsed = Draft | ParsedStatement | ParsedMissing


@dataclass(slots=True)
class AnswerParser:
    _buffer: str = ""
    _inside: str | None = None
    _about: str | None = None
    _quote_passage: str | None = None
    _in_quote: bool = False
    _text: list[str] = field(default_factory=list)
    _quote: list[str] = field(default_factory=list)
    _quotes: list[QuotedText] = field(default_factory=list)

    def feed(self, piece: str) -> Iterator[Parsed]:
        self._buffer += piece
        while match := _TAG.search(self._buffer):
            yield from self._take_text(self._buffer[: match.start()])
            self._buffer = self._buffer[match.end() :]
            yield from self._take_tag(match[2], closing=match[1] == "/", attribute=match[3])
        # Hold back a possible half-received tag; everything before it is certain.
        keep_from = self._buffer.rfind("<", max(0, len(self._buffer) - _LONGEST_TAG))
        ready = self._buffer if keep_from == -1 else self._buffer[:keep_from]
        self._buffer = self._buffer[len(ready) :]
        yield from self._take_text(ready)

    def _take_text(self, text: str) -> Iterator[Parsed]:
        if not text or self._inside is None:
            return
        if self._in_quote:
            self._quote.append(text)
            return
        self._text.append(text)
        if self._inside == "statement":
            yield Draft(text)

    def _take_tag(self, name: str, *, closing: bool, attribute: str | None) -> Iterator[Parsed]:
        if name == "quote":
            if closing and self._in_quote:
                self._quotes.append(QuotedText(self._quote_passage, "".join(self._quote).strip()))
            self._quote = []
            self._quote_passage = attribute
            self._in_quote = not closing and self._inside == "statement"
            return
        if closing and name == self._inside:
            text = _tidy("".join(self._text))
            if text and name == "statement":
                yield ParsedStatement(text, tuple(self._quotes), self._about)
            elif text:
                yield ParsedMissing(text, self._about)
        self._inside = None if closing else name
        self._about = attribute
        self._in_quote = False
        self._text, self._quote, self._quotes = [], [], []


def _tidy(text: str) -> str:
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", text)).strip()
