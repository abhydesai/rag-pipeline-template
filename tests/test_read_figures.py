"""Rule 30: which digits of a text are read as figures, and their values."""

from decimal import Decimal

from rag_pipeline.read_figures import read_figures


def values(text: str) -> list[Decimal]:
    return [figure.value for figure in read_figures(text)]


def test_a_number_is_read_with_its_commas_signs_and_units_left_out() -> None:
    text = "Pay is $1,299.50 for 19 days, 50% more in a 90-day period."

    assert values(text) == [Decimal("1299.50"), 19, 50, 90]
    assert read_figures(text)[0].written == "1,299.50"


def test_two_ways_to_write_one_number_have_equal_values() -> None:
    assert values("19") == values("19.0")
    assert values("1,500") == values("1500")


def test_a_comma_between_two_numbers_of_a_list_is_not_a_thousands_comma() -> None:
    assert values("after 5, 10 and 15 years, or 12,3456") == [5, 10, 15, 12, 3456]


def test_a_citation_marker_and_a_section_number_are_not_figures() -> None:
    assert values("Section 5.2.1 gives 19 days [2] and 1.5 hours [13].") == [
        19,
        Decimal("1.5"),
    ]


def test_a_list_number_at_the_start_of_a_line_is_not_a_figure() -> None:
    text = "Do this:\n1. Wait 5 days.\n  2) Send 3 forms."

    assert values(text) == [5, 3]


def test_a_list_number_before_bracketed_text_that_is_no_marker_is_not_a_figure() -> None:
    assert values("1. [Send the form](/forms) within 5 days.") == [5]


def test_a_list_number_before_a_marker_and_its_item_is_not_a_figure() -> None:
    assert values("1. [1] Wait 5 days.\n2. [2][3] Send 3 forms.") == [5, 3]


def test_a_time_is_read_as_two_figures() -> None:
    assert values("9:00") == [9, 0]


def test_a_decimal_without_a_leading_zero_has_the_value_of_one_with_it() -> None:
    assert values(".5 hours") == values("0.5 hours") != values("5 hours")
    assert values("form No.5") == [5]


def test_a_number_that_starts_a_line_without_text_after_it_is_a_figure() -> None:
    assert values("19. [1]") == [19]
    assert values("19 days are given.") == [19]


def test_a_number_written_in_words_is_not_read() -> None:
    assert values("two weeks and a half") == []
