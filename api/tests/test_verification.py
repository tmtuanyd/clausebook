import pytest

from clausebook.domain.verification import Match, Source, find_quote, unsupported_figures

CLAUSE = Source(
    "c1",
    100,
    "8.2 The total liability of either party shall not exceed $1,000,000 in\n"
    "any contract year, except for breach of Section 5.",
)
OTHER = Source("c2", 900, "This Agreement is governed by the laws of the State of Oregon.")


def quoted(quote: str, cited: str | None = "c1") -> str | None:
    matches = find_quote(quote, cited, [CLAUSE, OTHER])
    texts = {source.chunk_id: source for source in (CLAUSE, OTHER)}
    parts = [
        texts[m.chunk_id].text[m.start - texts[m.chunk_id].start : m.end - texts[m.chunk_id].start]
        for m in matches
    ]
    return " | ".join(parts) or None


def test_finds_an_exact_quote_and_its_position_in_the_document() -> None:
    start = 100 + CLAUSE.text.index("shall not")
    assert find_quote("shall not exceed $1,000,000", "c1", [CLAUSE]) == [
        Match("c1", start, start + len("shall not exceed $1,000,000"))
    ]


@pytest.mark.parametrize(
    "quote",
    [
        "exceed $1,000,000 in any contract year",  # a line break in the source
        "THE TOTAL LIABILITY OF EITHER PARTY",
        "“The total liability of either party”",
        "The  total liability\nof either party,",
    ],
)
def test_ignores_spacing_case_and_punctuation(quote: str) -> None:
    assert quoted(quote) is not None


@pytest.mark.parametrize(
    "quote",
    [
        "The total liability of either party shall exceed $1,000,000",  # "not" left out
        "shall not exceed $2,000,000",
        "shall not exceed $1,000",  # the beginning of a larger number
        "otal liability of either party",  # the end of a word
        "The total liability of either part",  # the beginning of a word
        "total liability of each party shall not exceed",
        "The liability cap is one million dollars",
    ],
)
def test_rejects_a_quote_with_any_changed_word_or_number(quote: str) -> None:
    assert quoted(quote) is None


def test_rejects_quotes_too_short_to_prove_anything() -> None:
    assert quoted("the party") is None


def test_ellipsis_joins_parts_that_are_in_order() -> None:
    assert quoted("The total liability … shall not exceed $1,000,000") == (
        "The total liability | shall not exceed $1,000,000"
    )
    assert quoted("shall not exceed $1,000,000 ... The total liability") is None


def test_ellipsis_cannot_join_two_passages() -> None:
    assert quoted("The total liability of either party … laws of the State of Oregon") is None


def test_a_true_quote_with_the_wrong_label_is_found_where_it_really_is() -> None:
    assert quoted("governed by the laws of the State of Oregon", cited="c1") is not None
    assert quoted("governed by the laws of the State of Oregon", cited="P99") is not None


@pytest.mark.parametrize(
    ("statement", "quote", "expected"),
    [
        ("Notice is 30 days.", "upon thirty (30) days notice", []),
        ("Notice is 60 days.", "upon thirty (30) days notice", ["60"]),
        ("The cap is $12 million.", "not exceed $12,000,000", []),
        ("The cap is $12,000.", "not exceed $12,000,000", ["12,000"]),
        ("Interest is 1.5%.", "one and one-half percent (1.5%)", []),
        ("Signed on 5 May.", "the 05 day of May", []),
        ("It renews yearly.", "renews each year", []),
    ],
)
def test_flags_figures_that_the_quote_does_not_contain(
    statement: str, quote: str, expected: list[str]
) -> None:
    assert unsupported_figures(statement, [quote]) == expected
