"""Rules 26 to 29: sections cut at headings, their paths, and the shapes of input."""

from pathlib import Path

from rag_pipeline.index_documents import index_document
from rag_pipeline.load_documents import load_documents
from rag_pipeline.pipeline_types import ChunkText
from rag_pipeline.split_at_headings import split_at_headings
from rag_pipeline.split_into_chunks import split_into_chunks
from tests.in_memory_chunk_store import InMemoryChunkStore

MANUAL = """Read this manual before the first use.

# 3. Care
## Cleaning
### 3.1 Daily cleaning
Wipe the tray each day.
### 3.2 Descaling
Descale every 41 days.
## Storage
Keep it dry.
# 4. Repairs
A repair takes 9 days.
"""


def texts_and_metadata(pieces: list[ChunkText]) -> list[tuple[str, dict[str, str]]]:
    return [(piece.text, dict(piece.metadata)) for piece in pieces]


def test_each_section_starts_with_its_heading_path_and_names_its_section() -> None:
    assert texts_and_metadata(split_at_headings(MANUAL)) == [
        ("Read this manual before the first use.", {}),
        (
            "3. Care > Cleaning > 3.1 Daily cleaning\nWipe the tray each day.",
            {"section_number": "3.1", "section_title": "Daily cleaning"},
        ),
        (
            "3. Care > Cleaning > 3.2 Descaling\nDescale every 41 days.",
            {"section_number": "3.2", "section_title": "Descaling"},
        ),
        ("3. Care > Storage\nKeep it dry.", {"section_title": "Storage"}),
        (
            "4. Repairs\nA repair takes 9 days.",
            {"section_number": "4", "section_title": "Repairs"},
        ),
    ]


def test_a_long_section_is_split_and_each_part_keeps_its_path_within_the_length() -> None:
    body = " ".join(f"Sentence {n} of the long section." for n in range(200))
    text = f"# 5. Leave\n## 5.2 Vacation\n{body}\n# 6. Pay\nPaid monthly."

    pieces = split_at_headings(text, max_characters=300)

    vacation = [piece for piece in pieces if piece.text.startswith("5. Leave")]
    assert len(vacation) > 1
    assert max(len(piece.text) for piece in pieces) <= 300
    for piece in vacation:
        assert piece.text.startswith("5. Leave > 5.2 Vacation\n")
        assert piece.metadata["section_number"] == "5.2"
    held = "".join(piece.text.split("\n", 1)[1] for piece in vacation)
    assert "".join(held.split()) == "".join(body.split())


def test_a_text_without_headings_gives_the_plain_splitters_chunks() -> None:
    text = "\n\n".join(f"Paragraph {n} says one thing. Then another." for n in range(30))

    pieces = split_at_headings(text, max_characters=200)

    assert [piece.text for piece in pieces] == split_into_chunks(text, 200)
    assert all(piece.metadata == {} for piece in pieces)


def test_a_hash_line_inside_a_code_block_is_not_a_heading() -> None:
    text = "# Setup\n```sh\n# install it\nmake install\n```\n"

    (piece,) = split_at_headings(text)

    assert piece.text.startswith("Setup\n```sh\n# install it")


def test_a_shorter_fence_shown_inside_a_code_block_does_not_close_it() -> None:
    text = "# Setup\n````md\n```sh\n```\n# install it\n````\n## After\nDone."

    pieces = split_at_headings(text)

    assert [piece.metadata["section_title"] for piece in pieces] == ["Setup", "After"]
    assert "# install it" in pieces[0].text


def test_a_line_of_inline_code_does_not_open_a_code_block() -> None:
    pieces = split_at_headings("# Use\n```name``` is a name.\n## After\nDone.")

    assert [piece.metadata["section_title"] for piece in pieces] == ["Use", "After"]


def test_a_heading_indented_by_up_to_three_spaces_starts_a_section() -> None:
    pieces = split_at_headings("# Care\nWipe it.\n   ## 3.2 Descaling\nDescale it.")

    assert pieces[1].text == "Care > 3.2 Descaling\nDescale it."


def test_a_long_heading_path_keeps_its_end_and_the_chunk_its_length() -> None:
    headings = "\n".join(f"{'#' * level} Heading of level {level}" for level in (1, 2, 3))

    (piece,) = split_at_headings(f"{headings}\nThe text.", max_characters=100)

    path, text = piece.text.split("\n")
    assert len(path) == 25
    assert path.endswith("Heading of level 3")
    assert text == "The text."
    assert len(piece.text) <= 100


def test_one_long_file_many_sectioned_files_and_plain_files_index_the_same_way(
    tmp_path: Path,
) -> None:
    (tmp_path / "manual.md").write_text(f"---\ndocument_id: KT-1\n---\n{MANUAL}")
    (tmp_path / "care.md").write_text("# 3.2 Descaling\nDescale every 41 days.")
    (tmp_path / "notes.txt").write_text("The kettle holds 1.7 litres.")
    store = InMemoryChunkStore()

    for document in load_documents(tmp_path):
        index_document(document, split_at_headings, store)

    sections = {
        chunk.id: chunk.metadata.get("section_number") for chunk in store.chunks.values()
    }
    assert sections == {
        "KT-1#0000": None,
        "KT-1#0001": "3.1",
        "KT-1#0002": "3.2",
        "KT-1#0003": None,
        "KT-1#0004": "4",
        "care#0000": "3.2",
        "notes#0000": None,
    }
