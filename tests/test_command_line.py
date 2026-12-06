"""The commands' own logic: when `evaluate` stops, and what an error returns."""

import json
from pathlib import Path

import pytest

from rag_pipeline.command_line import main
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


def test_a_missing_setting_ends_a_command_with_1_and_names_the_variable(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ENVIRON:
        monkeypatch.delenv(name, raising=False)

    assert main(["delete", "warranty"]) == 1
    assert "RAG_RETRIEVAL_URL" in capsys.readouterr().err
