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


def test_front_matter_gives_the_id_and_it_and_html_comments_leave_the_text(
    tmp_path: Path,
) -> None:
    (tmp_path / "manual-v2.md").write_text(
        '---\ntitle: Manual\ndocument_id: "KT-1"\n---\n<!-- page: 1 -->\n'
        "# Care\nWipe the tray.<!-- a\nlong note -->\n"
    )
    (tmp_path / "no-id.md").write_text("---\ntitle: Notes\n---\nA note.")

    documents = load_documents(tmp_path)

    assert {document.id: document.text for document in documents} == {
        "KT-1": "\n# Care\nWipe the tray.\n",
        "no-id": "A note.",
    }


def test_empty_front_matter_is_left_out_and_a_later_rule_is_kept(tmp_path: Path) -> None:
    (tmp_path / "warranty.md").write_text("---\n---\nThe warranty.\n\n---\n\nKeep it.\n")

    (document,) = load_documents(tmp_path)

    assert (document.id, document.text) == (
        "warranty",
        "The warranty.\n\n---\n\nKeep it.\n",
    )


@pytest.mark.parametrize(
    "line",
    ['document_id: "KT-1" # stable', "document_id: KT-1 # stable", "document_id: KT-1"],
)
def test_a_comment_after_the_front_matter_id_is_not_part_of_it(
    tmp_path: Path, line: str
) -> None:
    (tmp_path / "manual.md").write_text(f"---\n{line}\n---\nText.")

    assert [document.id for document in load_documents(tmp_path)] == ["KT-1"]


def test_two_versions_of_one_document_in_a_folder_are_refused(tmp_path: Path) -> None:
    (tmp_path / "manual-v1.md").write_text("---\ndocument_id: KT-1\n---\nOld.")
    (tmp_path / "manual-v2.md").write_text("---\ndocument_id: KT-1\n---\nNew.")

    with pytest.raises(ValueError, match="KT-1"):
        load_documents(tmp_path)


def test_a_path_that_is_not_a_folder_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a folder"):
        load_documents(tmp_path / "no-such-folder")
