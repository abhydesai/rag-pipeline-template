"""The figures of an answer that no passage cited in their sentence holds."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from rag_pipeline.pipeline_types import Citation
from rag_pipeline.read_figures import read_figures

_MARKER = re.compile(r"\[(\d+)\]")
_MARKERS = r"(?:[ \t]*\[\d+\])"
# The next line, when it holds markers and nothing else.
_MARKER_LINE = rf"(?:[ \t]*\n{_MARKERS}+[ \t]*(?=\n|$))"
# The last full stop of an abbreviation of single letters, such as "a.m.".
_AFTER_ABBREVIATION = r"(?<=\b[A-Za-z]\.[A-Za-z])"
# A sentence ends at a full stop, question mark or exclamation mark before white
# space, and at a line break. Markers written after the mark on its line, or alone on
# the next line, stay with the sentence. The full stop of an abbreviation ends a
# sentence only before a marker, a capital letter or the end of the text: cut at the
# "a.m." of "10:00 a.m. to 5:00 p.m. [1]", the first time would lose its marker.
_SENTENCE_END = re.compile(
    rf"(?:(?<!\b[A-Za-z]\.[A-Za-z])\.|[!?]){_MARKERS}*{_MARKER_LINE}?(?=\s|$)"
    rf"|{_AFTER_ABBREVIATION}\.(?:{_MARKERS}+{_MARKER_LINE}?|{_MARKER_LINE})(?=\s|$)"
    rf"|{_AFTER_ABBREVIATION}\.(?=\s+[A-Z]|\s*$)"
    rf"|\n(?!{_MARKERS}+[ \t]*(?:\n|$))"
)
# A list number at the start of a line, with any markers written straight after it.
_LIST_NUMBER = re.compile(rf"\s*\d+[.)]{_MARKERS}*")
_TEXT_ON_THE_LINE = re.compile(r"[ \t]*\S")


@dataclass(frozen=True)
class UnsupportedFigure:
    """A figure of an answer that is in no passage its sentence cites."""

    written: str
    sentence: str  # the sentence of the answer that holds it


def unsupported_figures(
    answer_text: str, citations: Sequence[Citation], questions: Sequence[str]
) -> tuple[UnsupportedFigure, ...]:
    """Name each figure of the answer that its cited passages and the questions lack.

    The check reads numbers written in digits and compares their values. A figure the
    model works out from the passages is named, and a figure of the passage that is
    attached to the wrong item is not. The cut into sentences covers an answer written
    as the prompt asks, with a marker after each statement, and not every layout.
    """
    passages = {citation.marker: citation.source.chunk.text for citation in citations}
    in_questions = _values(questions)
    in_any_passage = _values(passages.values())
    unsupported = []
    for sentence in _sentences(answer_text):
        cited = [
            passages[int(number)]
            for number in _MARKER.findall(sentence)
            if int(number) in passages
        ]
        # A sentence with no marker is checked against every passage the answer cites.
        supported = in_questions | (_values(cited) if cited else in_any_passage)
        unsupported += [
            UnsupportedFigure(figure.written, sentence)
            for figure in read_figures(sentence)
            if figure.value not in supported
        ]
    return tuple(unsupported)


def _values(texts: Iterable[str]) -> set[Decimal]:
    return {figure.value for text in texts for figure in read_figures(text)}


def _sentences(text: str) -> list[str]:
    sentences = []
    start = 0
    for end in _SENTENCE_END.finditer(text):
        if _is_a_list_number(text, start, end.end()):
            continue
        sentences.append(text[start : end.end()].strip())
        start = end.end()
    sentences.append(text[start:].strip())
    return [sentence for sentence in sentences if sentence]


def _is_a_list_number(text: str, start: int, end: int) -> bool:
    """Say whether the piece is "1." at the start of a line, with its item after it.

    Alone on its line, or in the middle of a line, such a piece is a sentence of its
    own, as the reply "19. [1]" is.
    """
    at_line_start = start == 0 or text[start - 1] == "\n"
    return (
        at_line_start
        and _LIST_NUMBER.fullmatch(text, start, end) is not None
        and _TEXT_ON_THE_LINE.match(text, end) is not None
    )
