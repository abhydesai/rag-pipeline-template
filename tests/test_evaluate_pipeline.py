"""Rules 19 to 22 and 34: the scores worked by hand, the scorer and the quotes."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from rag_pipeline.evaluate_pipeline import (
    CaseResult,
    EvalCase,
    RelevantFact,
    RelevantPassage,
    format_report,
    holds_required_text,
    load_eval_cases,
    quotes_not_in_documents,
    run_cases,
    score_answers,
    score_retrieval,
)
from rag_pipeline.pipeline_types import (
    Abstention,
    Answer,
    Chunk,
    Citation,
    Document,
    Pipeline,
    RetrievedChunk,
    Turn,
)
from rag_pipeline.prompts import DEFAULT_PROMPTS
from tests.in_memory_chunk_store import InMemoryChunkStore
from tests.scripted_chat_model import ScriptedChatModel

MIN_SCORE = 0.5


def found(document_id: str, text: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(Chunk(f"{document_id}#0000", document_id, 0, text, {}), score)


def case(case_id: str, *relevant: tuple[str, str], required: str = "") -> EvalCase:
    facts = tuple(RelevantFact((RelevantPassage(doc, q),)) for doc, q in relevant)
    return EvalCase(case_id, "A question?", (), facts, (required,) if required else ())


def result(
    of: EvalCase,
    retrieved: list[RetrievedChunk],
    text: str | None = None,
    cited: RetrievedChunk | None = None,
) -> CaseResult:
    passages = tuple(one for one in retrieved if one.score >= MIN_SCORE)
    citations = (Citation(1, cited),) if cited else ()
    abstention = None if text else Abstention.NO_PASSAGE_ABOVE_THRESHOLD
    answer = Answer(
        of.question, of.question, tuple(retrieved), passages, text, citations, abstention
    )
    return CaseResult(of, answer)


def made_up_results() -> list[CaseResult]:
    repair = found("repair", "A repair takes 9 days.", 0.9)
    warranty = found("warranty", "The pump's warranty is   31 Months.", 0.8)
    returns = found("returns", "A return is accepted within 17 days.", 0.3)
    return [
        # One of two relevant passages, at rank 2. Answered, right, cited rightly.
        result(
            case("two-facts", ("warranty", "31 months"), ("price", "440"), required="31"),
            [repair, warranty],
            "It is 31 months [1].",
            warranty,
        ),
        # The quote is retrieved in another document only. Answered, wrong, cited wrongly.
        result(
            case("wrong-document", ("price", "9 days"), required="440"),
            [repair],
            "It takes 9 days [1].",
            repair,
        ),
        # The relevant chunk is first and below the threshold, so it abstained.
        result(case("below-threshold", ("returns", "17 days"), required="17"), [returns]),
        # Two cases the documents cannot answer: one stopped, one answered.
        result(case("off-topic"), [returns]),
        result(case("on-topic"), [repair], "It takes 9 days [1].", repair),
    ]


def test_the_scores_equal_the_values_worked_by_hand() -> None:
    results = made_up_results()

    retrieval = score_retrieval(results)
    answers = score_answers(results, holds_required_text)

    # Answerable: recall 1/2, 0 and 1; reciprocal rank 1/2, 0 and 1.
    assert retrieval.recall_at_k == pytest.approx(0.5)
    assert retrieval.mean_reciprocal_rank == pytest.approx(0.5)
    assert retrieval.stopped_at_threshold == pytest.approx(1 / 2)
    assert answers.answered_when_answerable == pytest.approx(2 / 3)
    assert answers.abstained_when_unanswerable == pytest.approx(1 / 2)
    assert answers.answer_correct == pytest.approx(1 / 3)
    assert answers.citation_correct == pytest.approx(1 / 2)
    assert answers.figures_supported == pytest.approx(1)


def test_changing_only_the_answers_texts_leaves_the_retrieval_scores_unchanged() -> None:
    results = made_up_results()
    with_other_texts = [
        CaseResult(one.case, replace(one.answer, text="Another text.", citations=()))
        for one in results
    ]

    assert score_retrieval(with_other_texts) == score_retrieval(results)


def test_another_scorer_changes_answer_correct_and_no_other_score() -> None:
    results = made_up_results()

    def accept_every_answer(answer_text: str, case: EvalCase) -> bool:
        return True

    built = score_answers(results, holds_required_text)
    other = score_answers(results, accept_every_answer)

    # The abstention on an answerable case stays wrong under any scorer.
    assert other.answer_correct == pytest.approx(2 / 3)
    assert replace(other, answer_correct=built.answer_correct) == built


def test_an_answer_with_a_figure_its_cited_passage_lacks_counts_against_figures() -> None:
    results = made_up_results()
    # The answer the documents cannot support counts too. Its passage says 9 days.
    on_topic = results[-1]
    results[-1] = CaseResult(
        on_topic.case, replace(on_topic.answer, text="It takes 12 days [1].")
    )

    answers = score_answers(results, holds_required_text)
    report = format_report(results, holds_required_text, has_threshold=True)

    assert answers.figures_supported == pytest.approx(2 / 3)
    assert 'on-topic: 12 in "It takes 12 days [1]."' in report


def test_the_report_says_what_the_scorer_said_of_an_answer_with_such_a_figure() -> None:
    warranty = found("warranty", "The pump's warranty is 31 months.", 0.9)
    results = [
        # The required text is in the answer, and 3 is in no passage.
        result(
            case("accepted", ("warranty", "31 months"), required="31"),
            [warranty],
            "It is 31 months, or 3 years [1].",
            warranty,
        ),
        result(
            case("refused", ("warranty", "31 months"), required="31"),
            [warranty],
            "It is 13 months [1].",
            warranty,
        ),
        result(case("on-topic"), [warranty], "It is 13 months [1].", warranty),
    ]

    report = format_report(results, holds_required_text, has_threshold=True)

    assert "accepted: 3 in" in report and "(the scorer accepted the answer)" in report
    assert 'refused: 13 in "It is 13 months [1]." (the scorer refused' in report
    assert 'on-topic: 13 in "It is 13 months [1]." (the documents cannot' in report


def test_the_report_gives_the_share_stopped_at_the_threshold_only_with_one() -> None:
    results = made_up_results()

    with_one = format_report(results, holds_required_text, has_threshold=True)
    without = format_report(results, holds_required_text, has_threshold=False)

    assert "  stopped_at_threshold: 0.500" in with_one
    assert "stopped_at_threshold" not in without
    assert "Retrieval, before the model" in without
    assert "to set the threshold from" not in without
    assert "  recall_at_k:" in without and "  mean_reciprocal_rank:" in without
    assert "Highest score retrieved per case" in without


def test_the_report_asks_the_scorer_once_for_each_answer() -> None:
    asked: list[str] = []

    def scorer(answer_text: str, case: EvalCase) -> bool:
        asked.append(case.id)
        return True

    results = made_up_results()
    # An answerable case whose answer holds a figure that is in no passage.
    results[0] = CaseResult(
        results[0].case, replace(results[0].answer, text="It is 13 months [1].")
    )

    format_report(results, scorer, has_threshold=True)

    assert asked == ["two-facts", "wrong-document"]


def test_a_figure_of_the_standalone_question_is_supported() -> None:
    repair = found("repair", "A repair takes longer after the warranty ends.", 0.9)
    asked = result(
        case("follow-up"), [repair], "After 5 years it takes longer [1].", repair
    )
    rewritten = replace(asked.answer, standalone_question="And a repair after 5 years?")

    scores = score_answers([CaseResult(asked.case, rewritten)], holds_required_text)

    assert scores.figures_supported == pytest.approx(1)
    assert score_answers([asked], holds_required_text).figures_supported == 0


def test_a_score_over_no_cases_is_none() -> None:
    only_unanswerable = [one for one in made_up_results() if not one.case.relevant]

    assert score_retrieval(only_unanswerable).recall_at_k is None
    assert score_answers(only_unanswerable, holds_required_text).answer_correct is None
    assert score_retrieval([]).stopped_at_threshold is None


def test_the_required_text_is_matched_with_case_ignored_and_all_of_it() -> None:
    both = EvalCase("c", "A question?", (), (), ("31 Months", "pump"))

    assert holds_required_text("The PUMP has 31 months.", both)
    assert not holds_required_text("It has 31 months.", both)


def test_quotes_not_in_documents_names_each_case_whose_quote_is_absent() -> None:
    documents = [Document("warranty", "The pump's warranty\nis 31   Months.", {})]
    cases = [
        case("fits", ("warranty", "warranty is 31 months")),
        case("changed-text", ("warranty", "36 months")),
        case("no-such-document", ("price", "31 months")),
        case("unanswerable"),
    ]

    either = EvalCase(
        "one-of-two-absent",
        "A question?",
        (),
        (
            RelevantFact(
                (RelevantPassage("warranty", "31 months"), RelevantPassage("faq", "31"))
            ),
        ),
        ("31",),
    )

    assert quotes_not_in_documents([*cases, either], documents) == [
        "changed-text",
        "no-such-document",
        "one-of-two-absent",
    ]


def test_the_cases_file_gives_cases_with_their_turns_and_passages(tmp_path: Path) -> None:
    lines = [
        {
            "id": "follow-up",
            "question": "And the filter?",
            "history": [{"role": "user", "text": "How long is the pump's warranty?"}],
            "relevant": [{"document_id": "warranty", "quote": "31 months"}],
            "required_text": ["31"],
        },
        {"id": "off-topic", "question": "Who founded the company?"},
    ]
    path = tmp_path / "cases.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n\n")

    follow_up, off_topic = load_eval_cases(path)

    assert follow_up.history == (Turn("user", "How long is the pump's warranty?"),)
    warranty = RelevantPassage("warranty", "31 months")
    assert follow_up.relevant == (RelevantFact((warranty,)),)
    assert follow_up.required_text == ("31",)
    assert (off_topic.history, off_topic.relevant, off_topic.required_text) == (
        (),
        (),
        (),
    )


def test_a_fact_stated_in_two_documents_is_found_and_cited_through_either(
    tmp_path: Path,
) -> None:
    case_line = {
        "id": "warranty",
        "question": "How long is the pump's warranty?",
        "relevant": [
            {
                "any_of": [
                    {"document_id": "warranty", "quote": "31 months"},
                    {"document_id": "faq", "quote": "31 months"},
                ]
            }
        ],
        "required_text": ["31"],
    }
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(case_line) + "\n")
    (loaded,) = load_eval_cases(path)
    repair = found("repair", "A repair takes 9 days.", 0.9)
    faq = found("faq", "The warranty is 31 months.", 0.8)

    results = [result(loaded, [repair, faq], "It is 31 months [1].", faq)]

    assert score_retrieval(results).recall_at_k == 1
    assert score_retrieval(results).mean_reciprocal_rank == pytest.approx(1 / 2)
    assert score_answers(results, holds_required_text).citation_correct == 1


def test_a_line_that_is_not_a_case_is_named_by_its_number(tmp_path: Path) -> None:
    path = tmp_path / "cases.jsonl"
    path.write_text('{"id": "a", "question": "A question?"}\n{"id": "b"}\n')

    with pytest.raises(ValueError, match="line 2"):
        load_eval_cases(path)


def test_a_fact_with_no_passage_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "cases.jsonl"
    case_line = {
        "id": "a",
        "question": "A question?",
        "relevant": [{"any_of": []}],
        "required_text": ["31"],
    }
    path.write_text(json.dumps(case_line) + "\n")

    with pytest.raises(ValueError, match="line 1"):
        load_eval_cases(path)


def test_a_case_with_a_relevant_passage_and_no_required_text_is_refused(
    tmp_path: Path,
) -> None:
    path = tmp_path / "cases.jsonl"
    case_line = {
        "id": "a",
        "question": "A question?",
        "relevant": [{"document_id": "warranty", "quote": "31 months"}],
    }
    path.write_text(json.dumps(case_line) + "\n")

    with pytest.raises(ValueError, match="line 1"):
        load_eval_cases(path)


def test_a_line_separator_inside_a_question_does_not_split_the_case(
    tmp_path: Path,
) -> None:
    path = tmp_path / "cases.jsonl"
    case_line = {"id": "a", "question": "First line\u2028second line?"}
    path.write_text(json.dumps(case_line, ensure_ascii=False) + "\n", encoding="utf-8")

    (loaded,) = load_eval_cases(path)

    assert loaded.question == "First line\u2028second line?"


def test_a_model_abstention_counts_as_abstained_and_not_as_stopped() -> None:
    passage = found("repair", "A repair takes 9 days.", 0.9)
    answer = Answer(
        "A question?",
        "A question?",
        (passage,),
        (passage,),
        None,
        (),
        Abstention.ANSWER_NOT_IN_PASSAGES,
    )
    results = [CaseResult(case("off-topic"), answer)]

    assert score_retrieval(results).stopped_at_threshold == 0
    assert score_answers(results, holds_required_text).abstained_when_unanswerable == 1


def test_a_run_asks_each_case_with_its_earlier_turns() -> None:
    store = InMemoryChunkStore()
    store.upsert([Chunk("warranty#0000", "warranty", 0, "the filter warranty", {})])
    model = ScriptedChatModel("the filter warranty", "It is 31 months [1].")
    pipeline = Pipeline(store, model, DEFAULT_PROMPTS, top_k=5, min_score=MIN_SCORE)
    follow_up = replace(case("follow-up"), history=(Turn("user", "The pump's?"),))

    (ran,) = run_cases([follow_up], pipeline)

    assert ran.case is follow_up
    assert ran.answer.standalone_question == "the filter warranty"
    assert ran.answer.text == "It is 31 months [1]."
