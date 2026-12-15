"""The figures of an answer that no passage cited in their sentence holds."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from rag_pipeline.pipeline_types import Citation
from rag_pipeline.read_figures import read_figures

_MARKER = re.compile(r"\[(\d+)\]")
# A sentence ends at a line break, or at a full stop, question mark or exclamation
# mark before white space. Markers written after that mark, or at the start of the
# next line, stay with the sentence. The full stop of an abbreviation of single
# letters, such as "a.m.", is not an end: cut there, a time would be left in a piece
# with no marker and checked against every cited passage.
_SENTENCE_END = re.compile(
    r"(?:(?<!\b[A-Za-z]\.[A-Za-z])\.|[!?])(?:\s*\[\d+\])*(?=\s|$)"
    r"|\n(?![ \t]*\[\d+\])"
)
_LIST_NUMBER_ALONE = re.compile(r"\s*\d+[.)]")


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
    attached to the wrong item is not.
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
        # "1." at the start of a line is a list number, and its item follows it. In
        # the middle of a line it is a sentence of its own, such as the reply "19.".
        at_line_start = start == 0 or text[start - 1] == "\n"
        if at_line_start and _LIST_NUMBER_ALONE.fullmatch(text, start, end.end()):
            continue
        sentences.append(text[start : end.end()].strip())
        start = end.end()
    sentences.append(text[start:].strip())
    return [sentence for sentence in sentences if sentence]
