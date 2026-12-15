"""Rules 31 to 33: an answer's figures against the passages its sentences cite."""

from rag_pipeline.check_figures import UnsupportedFigure, unsupported_figures
from rag_pipeline.pipeline_types import Chunk, Citation, RetrievedChunk


def citations(*passages: str) -> list[Citation]:
    """Citations with the markers 1 to n, one per passage text."""
    return [
        Citation(n, RetrievedChunk(Chunk(f"doc#{n:04d}", "doc", n, text, {}), 0.9))
        for n, text in enumerate(passages, 1)
    ]


def written(found: tuple[UnsupportedFigure, ...]) -> list[str]:
    return [figure.written for figure in found]


def test_an_answer_whose_figures_are_in_their_cited_passages_has_none_unsupported() -> (
    None
):
    cited = citations("Leave is 19 days a year.", "The cap is 1,500 dollars.")
    answer = "You get 19 days [1]. The cap is $1500.00 [2]."

    assert unsupported_figures(answer, cited, []) == ()


def test_a_figure_that_is_in_no_cited_passage_is_named_with_its_sentence() -> None:
    cited = citations("Leave is 19 days a year.")
    answer = "Leave is given yearly [1]. You get 15 days [1]."

    assert unsupported_figures(answer, cited, []) == (
        UnsupportedFigure("15", "You get 15 days [1]."),
    )


def test_a_figure_is_checked_against_the_passage_its_own_sentence_cites() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")
    answer = "You get 30 days [1]. The cap is 30 days [2]."

    assert unsupported_figures(answer, cited, []) == (
        UnsupportedFigure("30", "You get 30 days [1]."),
    )


def test_a_sentence_with_two_markers_may_take_a_figure_from_either_passage() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")

    assert unsupported_figures("19 days, up to 30 [1][2].", cited, []) == ()


def test_a_marker_after_the_full_stop_belongs_to_the_sentence_before_it() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")
    answer = "You get 19 days. [1] The cap is 30 days. [2]"

    assert unsupported_figures(answer, cited, []) == ()


def test_a_marker_on_the_next_line_belongs_to_the_sentence_before_it() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")

    for answer in (
        "You get 30 days.\n[1]\nThe cap is 30 days [2].",
        "You get 30 days.  \n[1]\nThe cap is 30 days [2].",
        "You get 30 days\n[1]\nThe cap is 30 days [2].",
    ):
        assert written(unsupported_figures(answer, cited, [])) == ["30"]


def test_the_full_stops_of_an_abbreviation_do_not_cut_a_time_from_its_marker() -> None:
    cited = citations(
        "Office hours start at 9:00 a.m.", "The window starts at 10:00 a.m."
    )
    answer = "Office hours are 10:00 a.m. to 5:00 p.m. here [1]. The window is 10:00 [2]."

    assert written(unsupported_figures(answer, cited, [])) == ["10", "5"]


def test_an_abbreviation_before_a_marker_or_a_capital_letter_ends_its_sentence() -> None:
    cited = citations(
        "Office hours start at 9:00 a.m.", "The window starts at 10:00 a.m."
    )

    for answer, sentence in (
        (
            "Office hours start at 10:00 a.m. [1] The window starts at 10:00 [2].",
            "Office hours start at 10:00 a.m. [1]",
        ),
        (
            "The window starts at 10:00 [2]. Office hours start at 10:00 a.m.\n[1]",
            "Office hours start at 10:00 a.m.\n[1]",
        ),
    ):
        assert unsupported_figures(answer, cited, []) == (
            UnsupportedFigure("10", sentence),
        )


def test_a_marker_after_a_blank_line_or_before_text_starts_a_new_sentence() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")
    answer = "You get 30 days [1].\n\n[2] The cap is 30 days."

    assert unsupported_figures(answer, cited, []) == (
        UnsupportedFigure("30", "You get 30 days [1]."),
    )


def test_a_list_number_with_a_marker_before_its_item_is_not_checked() -> None:
    cited = citations("Leave is 19 days a year.", "Sick time is 48 hours.")
    answer = "1. [1] Leave is 19 days.\n2. [2] Sick time is 48 hours."

    assert unsupported_figures(answer, cited, []) == ()
    for reply in ("19. [1]", "19. [1]."):
        assert written(unsupported_figures(reply, citations("No figure."), [])) == ["19"]


def test_a_sentence_with_no_marker_is_checked_against_every_cited_passage() -> None:
    cited = citations("Leave is 19 days a year.", "The cap is 30 days.")
    answer = "You get 19 days, at most 30. That is 4 weeks. It is new [1]. Ask [2]."

    assert written(unsupported_figures(answer, cited, [])) == ["4"]


def test_a_figure_of_a_question_is_supported_in_every_sentence() -> None:
    cited = citations("Sick time is apart from the days of leave.")
    answer = "No, the 48 hours are apart from your 19 days [1]."
    questions = ["Are the 48 hours in my 19 days?", "Are 48 sick hours in 19 days?"]

    assert unsupported_figures(answer, cited, questions) == ()
    assert written(unsupported_figures(answer, cited, [])) == ["48", "19"]


def test_a_decimal_and_a_time_do_not_end_a_sentence() -> None:
    cited = citations("Work starts at 9:00 and a shift is 7.5 hours.")
    answer = "A shift is 7.5 hours from 9:00 [1]."

    assert unsupported_figures(answer, cited, []) == ()


def test_the_numbers_of_a_numbered_list_are_not_checked() -> None:
    cited = citations("Send the form within 5 days. A manager answers in 3 days.")
    answer = "The steps:\n1. Send the form within 5 days [1].\n2. Wait 3 days [1]."

    assert unsupported_figures(answer, cited, []) == ()


def test_a_figure_worked_out_from_the_passage_is_named() -> None:
    cited = citations("Leave is 14 days, and 5 more after 5 years.")

    assert written(unsupported_figures("That is 19 days in all [1].", cited, [])) == [
        "19"
    ]


def test_a_number_that_is_a_sentence_of_its_own_in_a_line_is_checked() -> None:
    cited = citations("Leave is 19 days a year.")
    answer = "How many days? 15. That is the rule [1]."

    assert unsupported_figures(answer, cited, []) == (UnsupportedFigure("15", "15."),)
