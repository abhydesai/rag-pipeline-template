"""The numbers written in digits in a text, each with its value."""

import re
from dataclasses import dataclass
from decimal import Decimal

# Digits that are not a figure: a citation marker, a list number at the start of a
# line, and a number with two or more dots, such as the section number 5.2.1. A list
# number is followed by text, after any markers, so a short reply such as "19. [1]"
# keeps its figure.
_NOT_A_FIGURE = re.compile(
    r"\[-?\d+\]|^[ \t]*\d+[.)](?=[ \t]+(?:\[\d+\][ \t]*)*(?!\[\d+\])[^\s.!?])|\d+(?:\.\d+){2,}",
    re.MULTILINE,
)
# A number with thousands commas, or a plain one, each with an optional decimal part,
# or a decimal part alone, such as ".5". The 5 of "No.5" is a plain number.
_NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?!\d)(?:\.\d+)?|\d+(?:\.\d+)?|(?<![\w.])\.\d+")


@dataclass(frozen=True)
class Figure:
    """One number of a text."""

    written: str  # as in the text, such as "1,299"
    value: Decimal


def read_figures(text: str) -> list[Figure]:
    """Give the figures of a text in its order, with signs and units left out."""
    # Each one is replaced by a space, so the text on its two sides stays apart.
    without_other_digits = _NOT_A_FIGURE.sub(" ", text)
    return [
        Figure(number.group(0), Decimal(number.group(0).replace(",", "")))
        for number in _NUMBER.finditer(without_other_digits)
    ]
