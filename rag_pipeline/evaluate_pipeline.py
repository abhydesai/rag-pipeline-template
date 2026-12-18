"""The evaluation: the cases, the run, the two sets of scores and the scorer."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from rag_pipeline.answer_question import answer_question
from rag_pipeline.check_figures import UnsupportedFigure, unsupported_figures
from rag_pipeline.pipeline_types import Answer, Document, Pipeline, RetrievedChunk, Turn


@dataclass(frozen=True)
class RelevantPassage:
    """Where a case's fact is: a document and a quote from the paragraph that holds it."""

    document_id: str
    quote: str  # a short phrase copied from one paragraph


@dataclass(frozen=True)
class RelevantFact:
    """A fact the answer needs, with each passage that states it; any one will do."""

    passages: tuple[RelevantPassage, ...]


@dataclass(frozen=True)
class EvalCase:
    """One question of the evaluation with what a right result holds."""

    id: str
    question: str
    history: tuple[Turn, ...]
    relevant: tuple[RelevantFact, ...]  # empty means the pipeline must abstain
    required_text: tuple[str, ...]


class AnswerScorer(Protocol):
    """Swap point: says whether an answer's text is right for its case."""

    def __call__(self, answer_text: str, case: EvalCase) -> bool: ...


def holds_required_text(answer_text: str, case: EvalCase) -> bool:
    """Accept an answer that holds every string of the case's required text."""
    text = answer_text.lower()
    return all(required.lower() in text for required in case.required_text)


@dataclass(frozen=True)
class CaseResult:
    """A case and what the pipeline gave for it."""

    case: EvalCase
    answer: Answer


@dataclass(frozen=True)
class RetrievalScores:
    """Scores of the chunks retrieved, before the threshold and the model."""

    recall_at_k: float | None
    mean_reciprocal_rank: float | None
    stopped_at_threshold: float | None


@dataclass(frozen=True)
class AnswerScores:
    """Scores of the answers and the abstentions."""

    answered_when_answerable: float | None
    abstained_when_unanswerable: float | None
    answer_correct: float | None
    citation_correct: float | None
    figures_supported: float | None


def load_eval_cases(path: Path) -> list[EvalCase]:
    """Read the cases of a JSONL file, one case per line."""
    cases = []
    # Iterating the file splits at newlines only; splitlines() would also split at
    # characters such as U+2028, which JSON allows inside a string.
    with path.open(encoding="utf-8") as lines:
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                cases.append(_case_from_json(json.loads(line)))
            except (KeyError, TypeError, ValueError) as error:
                message = f"{path}, line {number}: not a case: {error!r}"
                raise ValueError(message) from error
    return cases


def _case_from_json(case: dict) -> EvalCase:
    if case.get("relevant") and not case.get("required_text"):
        # Without it, holds_required_text would accept any answer to the case.
        raise ValueError("a case with a relevant fact needs required_text")
    return EvalCase(
        id=case["id"],
        question=case["question"],
        history=tuple(Turn(t["role"], t["text"]) for t in case.get("history", [])),
        relevant=tuple(_fact_from_json(fact) for fact in case.get("relevant", [])),
        required_text=tuple(case.get("required_text", [])),
    )


def _fact_from_json(fact: dict) -> RelevantFact:
    # A fact the documents state in several places lists each place under "any_of".
    passages = fact.get("any_of", [fact])
    if not passages:
        raise ValueError("a relevant fact needs at least one passage")
    return RelevantFact(
        tuple(RelevantPassage(one["document_id"], one["quote"]) for one in passages)
    )


def quotes_not_in_documents(
    cases: Sequence[EvalCase], documents: Sequence[Document]
) -> list[str]:
    """Name each case with a quote that is not in its document."""
    texts = {document.id: _normalized(document.text) for document in documents}
    return [
        case.id
        for case in cases
        if any(
            _normalized(passage.quote) not in texts.get(passage.document_id, "")
            for fact in case.relevant
            for passage in fact.passages
        )
    ]


def run_cases(cases: Sequence[EvalCase], pipeline: Pipeline) -> list[CaseResult]:
    """Ask the pipeline each case's question with its earlier turns."""
    return [
        CaseResult(case, answer_question(case.question, case.history, pipeline))
        for case in cases
    ]


def score_retrieval(results: Sequence[CaseResult]) -> RetrievalScores:
    """Score the chunks retrieved, including those below the threshold."""
    answerable, unanswerable = _split_by_answerable(results)
    return RetrievalScores(
        recall_at_k=_mean(answerable, _recall),
        mean_reciprocal_rank=_mean(answerable, _reciprocal_rank),
        stopped_at_threshold=_mean(unanswerable, lambda r: not r.answer.passages),
    )


def score_answers(results: Sequence[CaseResult], scorer: AnswerScorer) -> AnswerScores:
    """Score the answers and the abstentions, with the scorer for correctness."""
    answerable, unanswerable = _split_by_answerable(results)
    answered = [result for result in answerable if result.answer.text is not None]
    # The figures are checked in every answer, also one the documents cannot support.
    with_text = [result for result in results if result.answer.text is not None]

    def correct(result: CaseResult) -> bool:
        # An abstention on a case the documents answer counts as wrong.
        text = result.answer.text
        return text is not None and scorer(text, result.case)

    return AnswerScores(
        answered_when_answerable=_mean(answerable, lambda r: r.answer.text is not None),
        abstained_when_unanswerable=_mean(
            unanswerable, lambda r: r.answer.abstention is not None
        ),
        answer_correct=_mean(answerable, correct),
        citation_correct=_mean(answered, _cites_a_relevant_passage),
        figures_supported=_mean(with_text, lambda r: not _unsupported_figures(r)),
    )


def format_report(
    results: Sequence[CaseResult], scorer: AnswerScorer, *, has_threshold: bool = True
) -> str:
    """Give the two sets of scores and, per case, the highest score retrieved."""
    scorer = _asked_once(scorer)
    retrieval = vars(score_retrieval(results))
    answers = score_answers(results, scorer)
    if has_threshold:
        lines = ["Retrieval, before the threshold and the model"]
    else:
        # With no threshold the share would count only searches that returned no chunk.
        del retrieval["stopped_at_threshold"]
        lines = ["Retrieval, before the model"]
    lines += [f"  {name}: {_shown(value)}" for name, value in retrieval.items()]
    lines += ["Answers"]
    lines += [f"  {name}: {_shown(value)}" for name, value in vars(answers).items()]
    lines += ["Figures that no passage cited in their sentence holds"]
    lines += _unsupported_figure_lines(results, scorer) or ["  none"]
    if has_threshold:
        lines += ["Highest score retrieved per case, to set the threshold from"]
    else:
        lines += ["Highest score retrieved per case"]
    for result in results:
        scores = [found.score for found in result.answer.retrieved]
        kind = "answerable" if result.case.relevant else "unanswerable"
        outcome = result.answer.abstention or "answered"
        lines.append(
            f"  {result.case.id}: {_shown(max(scores, default=None))} ({kind}, {outcome})"
        )
    return "\n".join(lines)


def _unsupported_figure_lines(
    results: Sequence[CaseResult], scorer: AnswerScorer
) -> list[str]:
    """Give one line per unsupported figure, with what the scorer said of its answer."""
    lines = []
    for result in results:
        figures = _unsupported_figures(result)
        if not figures:
            continue
        # The scorer is not asked about a case with no right answer to compare with.
        if not result.case.relevant:
            verdict = "the documents cannot answer the case"
        elif scorer(result.answer.text or "", result.case):
            verdict = "the scorer accepted the answer"
        else:
            verdict = "the scorer refused the answer"
        lines += [
            f'  {result.case.id}: {figure.written} in "{figure.sentence}" ({verdict})'
            for figure in figures
        ]
    return lines


def _asked_once(scorer: AnswerScorer) -> AnswerScorer:
    """Wrap a scorer so the report's lines reuse the verdicts the scores counted."""
    verdicts: dict[tuple[str, EvalCase], bool] = {}

    def asked_once(answer_text: str, case: EvalCase) -> bool:
        key = (answer_text, case)
        if key not in verdicts:
            verdicts[key] = scorer(answer_text, case)
        return verdicts[key]

    return asked_once


def _split_by_answerable(
    results: Sequence[CaseResult],
) -> tuple[list[CaseResult], list[CaseResult]]:
    """Split the results into the cases with a relevant fact and those without."""
    answerable = [result for result in results if result.case.relevant]
    unanswerable = [result for result in results if not result.case.relevant]
    return answerable, unanswerable


def _mean(
    results: Sequence[CaseResult], value: Callable[[CaseResult], float]
) -> float | None:
    """Give the mean of a value over the results, or None over no results."""
    if not results:
        return None
    return sum(value(result) for result in results) / len(results)


def _normalized(text: str) -> str:
    """Lower the case and make each run of white space one space."""
    return " ".join(text.lower().split())


def _matches(found: RetrievedChunk, fact: RelevantFact) -> bool:
    # A document id with a quote, and not a chunk id: chunk ids change with the chunker.
    return any(
        found.chunk.document_id == passage.document_id
        and _normalized(passage.quote) in _normalized(found.chunk.text)
        for passage in fact.passages
    )


def _recall(result: CaseResult) -> float:
    relevant = result.case.relevant
    matched = [
        fact
        for fact in relevant
        if any(_matches(found, fact) for found in result.answer.retrieved)
    ]
    return len(matched) / len(relevant)


def _reciprocal_rank(result: CaseResult) -> float:
    for rank, found in enumerate(result.answer.retrieved, 1):
        if any(_matches(found, fact) for fact in result.case.relevant):
            return 1 / rank
    return 0.0


def _cites_a_relevant_passage(result: CaseResult) -> bool:
    return any(
        _matches(citation.source, fact)
        for citation in result.answer.citations
        for fact in result.case.relevant
    )


def _unsupported_figures(result: CaseResult) -> tuple[UnsupportedFigure, ...]:
    answer = result.answer
    # The rewrite can bring a figure of an earlier turn into the standalone question.
    questions = (answer.question, answer.standalone_question)
    # An abstention has no text, and so no figures.
    return unsupported_figures(answer.text or "", answer.citations, questions)


def _shown(value: float | None) -> str:
    return "none" if value is None else f"{value:.3f}"
