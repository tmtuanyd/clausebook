import pytest

from clausebook.domain.answer_parser import (
    AnswerParser,
    Draft,
    Parsed,
    ParsedMissing,
    ParsedStatement,
    QuotedText,
)

OUTPUT = (
    "Sure, here is the answer.\n"
    '<statement>Notice is 45 days. <quote passage="P2">forty-five (45) days</quote></statement>\n'
    "ignored text between tags\n"
    "<missing>The fee is not stated.</missing>"
)


def parse(text: str, size: int) -> list[Parsed]:
    parser = AnswerParser()
    pieces = [text[index : index + size] for index in range(0, len(text), size)]
    return [parsed for piece in pieces for parsed in parser.feed(piece)]


@pytest.mark.parametrize("size", [1, 2, 7, 23, 1000])
def test_the_result_does_not_depend_on_how_the_stream_is_cut(size: int) -> None:
    parsed = parse(OUTPUT, size)
    assert [item for item in parsed if not isinstance(item, Draft)] == [
        ParsedStatement("Notice is 45 days.", (QuotedText("P2", "forty-five (45) days"),)),
        ParsedMissing("The fee is not stated."),
    ]
    drafts = "".join(item.text for item in parsed if isinstance(item, Draft))
    assert drafts.strip() == "Notice is 45 days."


def test_draft_text_never_shows_quotes_tags_or_text_outside_the_markup() -> None:
    drafts = "".join(item.text for item in parse(OUTPUT, 3) if isinstance(item, Draft))
    assert "<" not in drafts
    assert "forty-five" not in drafts
    assert "Sure" not in drafts
    assert "ignored" not in drafts


def test_an_unfinished_statement_is_not_reported() -> None:
    parsed = parse('<statement>Half a sentence <quote passage="P1">and half a', 5)
    assert all(isinstance(item, Draft) for item in parsed)


def test_reads_the_column_of_a_review_cell() -> None:
    (cell,) = [
        item
        for item in parse(
            '<statement about="audit">None<quote passage="P1">x</quote></statement>', 9
        )
        if isinstance(item, ParsedStatement)
    ]
    assert cell.about == "audit"


def test_a_less_than_sign_in_the_text_is_kept() -> None:
    parsed = parse("<missing>Whether x < 5 is unclear.</missing>", 4)
    assert parsed == [ParsedMissing("Whether x < 5 is unclear.")]
