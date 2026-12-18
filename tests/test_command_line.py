"""The commands' own logic: when `evaluate` stops, and what an error returns."""

import json
from pathlib import Path

import pytest

from rag_pipeline import command_line
from rag_pipeline.command_line import main
from rag_pipeline.pipeline_types import Chunk, Pipeline
from rag_pipeline.prompts import DEFAULT_PROMPTS, NOT_IN_PASSAGES
from tests.in_memory_chunk_store import InMemoryChunkStore
from tests.scripted_chat_model import ScriptedChatModel
from tests.test_pipeline_settings import ENVIRON


def test_evaluate_stops_before_any_request_when_a_quote_is_not_in_its_document(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, value in ENVIRON.items():
        monkeypatch.setenv(name, value)
    (tmp_path / "documents").mkdir()
    (tmp_path / "documents" / "warranty.md").write_text("The warranty is 36 months.")
    case = {
        "id": "old-value",
        "question": "How long is the warranty?",
        "relevant": [{"document_id": "warranty", "quote": "31 months"}],
        "required_text": ["31"],
    }
    cases = tmp_path / "cases.jsonl"
    cases.write_text(json.dumps(case))

    # A request would fail the test: `tests/conftest.py` refuses every connection.
    status = main(["evaluate", str(cases), str(tmp_path / "documents")])

    assert status == 1
    assert "old-value" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("min_score", "in_report"), [("0", True), ("", False)], ids=["0", "left out"]
)
def test_evaluate_reports_the_share_stopped_only_when_a_threshold_is_set(
    min_score: str,
    in_report: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name, value in {**ENVIRON, "RAG_MIN_SCORE": min_score}.items():
        monkeypatch.setenv(name, value)
    (tmp_path / "documents").mkdir()
    (tmp_path / "documents" / "warranty.md").write_text("The warranty is 36 months.")
    cases = tmp_path / "cases.jsonl"
    cases.write_text(json.dumps({"id": "off-topic", "question": "How loud is it?"}))
    pipeline = Pipeline(
        InMemoryChunkStore(), ScriptedChatModel(), DEFAULT_PROMPTS, top_k=5, min_score=0
    )
    monkeypatch.setattr(command_line, "build_pipeline", lambda settings: pipeline)

    assert main(["evaluate", str(cases), str(tmp_path / "documents")]) == 0

    assert ("stopped_at_threshold" in capsys.readouterr().out) is in_report


def test_a_missing_setting_ends_a_command_with_1_and_names_the_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ENVIRON:
        monkeypatch.delenv(name, raising=False)

    assert main(["delete", "warranty"]) == 1
    assert "RAG_RETRIEVAL_URL" in capsys.readouterr().err


def test_chat_leaves_a_question_that_got_an_abstention_out_of_the_turns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in ENVIRON.items():
        monkeypatch.setenv(name, value)
    store = InMemoryChunkStore()
    store.upsert([Chunk("leave#0000", "leave", 0, "New employees get 15 days.", {})])
    model = ScriptedChatModel(
        "They get 15 days [1].",
        "How many sick days do new employees get?",
        NOT_IN_PASSAGES,
        "How many vacation days after five years?",
        "It is 20 days [1].",
    )
    pipeline = Pipeline(store, model, DEFAULT_PROMPTS, top_k=5, min_score=0.0)
    monkeypatch.setattr(command_line, "build_pipeline", lambda settings: pipeline)
    questions = iter(["How many vacation days?", "And sick days?", "And later?", ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(questions))

    assert main(["chat"]) == 0

    # Requests: answer, rewrite, answer, rewrite, answer. The last rewrite sees the
    # first question and its answer, and not the question that got an abstention.
    last_rewrite = model.requests[3][1].content
    assert "How many vacation days?" in last_rewrite
    assert "They get 15 days [1]." in last_rewrite
    assert "sick" not in last_rewrite


def test_index_of_a_path_that_is_not_a_folder_ends_with_1_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name, value in ENVIRON.items():
        monkeypatch.setenv(name, value)

    assert main(["index", str(tmp_path / "no-such-folder")]) == 1
    assert "not a folder" in capsys.readouterr().err
