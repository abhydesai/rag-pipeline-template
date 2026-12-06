"""Rule 23: the files of a folder as documents, with ids from their paths."""

from pathlib import Path

import pytest

from rag_pipeline.load_documents import load_documents


def test_ids_are_paths_inside_the_folder_and_other_kinds_of_file_are_skipped(
    tmp_path: Path,
) -> None:
    (tmp_path / "guides").mkdir()
    (tmp_path / "warranty.md").write_text("The warranty is 31 months.")
    (tmp_path / "guides" / "café.md").write_text("Le café ouvre.", encoding="utf-8")
    (tmp_path / "guides" / "repair.txt").write_text("A repair takes 9 days.")
    (tmp_path / "guides" / "diagram.svg").write_text("<svg/>")
    (tmp_path / "notes.md.bak").write_text("An old copy.")

    documents = load_documents(tmp_path)

    assert {document.id: document.text for document in documents} == {
        "guides/café": "Le café ouvre.",
        "guides/repair": "A repair takes 9 days.",
        "warranty": "The warranty is 31 months.",
    }


def test_two_files_that_give_one_id_are_refused(tmp_path: Path) -> None:
    (tmp_path / "warranty.md").write_text("One.")
    (tmp_path / "warranty.txt").write_text("Another.")

    with pytest.raises(ValueError, match="warranty"):
        load_documents(tmp_path)


def test_a_path_that_is_not_a_folder_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a folder"):
        load_documents(tmp_path / "no-such-folder")
