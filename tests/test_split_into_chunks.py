"""Rule 1: the chunks' length, their order and what they hold of the document."""

from rag_pipeline.split_into_chunks import split_into_chunks

DOCUMENT = "\n\n".join(
    f"Paragraph {n} opens here. It goes on with a second sentence, number {n}. "
    f"A third sentence closes paragraph {n}!"
    for n in range(40)
)


def without_white_space(text: str) -> str:
    return "".join(text.split())


def test_every_chunk_is_at_most_the_maximum_length() -> None:
    chunks = split_into_chunks(DOCUMENT, max_characters=200)

    assert len(chunks) > 1
    assert max(len(chunk) for chunk in chunks) <= 200


def test_the_chunks_in_order_hold_every_character_that_is_not_white_space() -> None:
    chunks = split_into_chunks(DOCUMENT, max_characters=200)

    assert without_white_space("".join(chunks)) == without_white_space(DOCUMENT)


def test_a_paragraph_longer_than_the_maximum_is_split_and_nothing_is_lost() -> None:
    paragraph = "word " * 300

    chunks = split_into_chunks(paragraph, max_characters=100)

    assert max(len(chunk) for chunk in chunks) <= 100
    assert without_white_space("".join(chunks)) == without_white_space(paragraph)


def test_a_cut_falls_at_a_sentence_end_when_each_sentence_fits() -> None:
    chunks = split_into_chunks("Read this first. Try it again.", max_characters=18)

    assert chunks == ["Read this first.", "Try it again."]


def test_a_text_of_white_space_alone_gives_no_chunks() -> None:
    assert split_into_chunks("  \n\n \t ") == []
