"""Decide which contracts a question is about.

"What does the Calm agreement say about renewal?" is about one contract.
"Which contracts cap liability?" is about all of them. The two need different
searches: the first wants the best passages of one document, the second wants
something from every document. A name match is enough to tell them apart, and
unlike a model call it is instant, free and easy to test.
"""

import re
from collections.abc import Mapping, Sequence

_WORD = re.compile(r"[a-z0-9]+")


def named_documents(question: str, names: Mapping[str, Sequence[str]]) -> list[str]:
    """Return the ids of the documents whose party names appear in the question."""
    asked = _words(question)
    return [
        document_id
        for document_id, aliases in names.items()
        if any(_contains(asked, _words(alias)) for alias in aliases)
    ]


def without_names(question: str, aliases: Sequence[str]) -> str:
    """Replace the names of the contract with "the contract".

    Once the search is limited to a contract, its name says nothing about which
    clause is meant. Left in, it is the strongest keyword of the question and
    pulls up the title page and the signatures.
    """
    for alias in sorted(aliases, key=len, reverse=True):
        words = r"[\W_]+".join(re.escape(word) for word in _WORD.findall(alias.lower()))
        if words:
            pattern = rf"(?:\bthe\s+)?\b{words}(?:['’]s)?\b"
            question = re.sub(pattern, "the contract", question, flags=re.IGNORECASE)
    return re.sub(r"\b(the contract)(?:\s+(?:and\s+)?the contract)+\b", r"\1", question)


def _words(text: str) -> list[str]:
    return _WORD.findall(re.sub(r"['’]s\b", "", text.lower()))


def _contains(words: Sequence[str], wanted: Sequence[str]) -> bool:
    size = len(wanted)
    return size > 0 and any(
        list(words[index : index + size]) == list(wanted) for index in range(len(words) - size + 1)
    )
