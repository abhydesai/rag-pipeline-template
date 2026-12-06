"""Write the example handbook as one Markdown file per chapter, in `chapters/`.

Cutting at the top-level headings is a choice made for this handbook, so that each
chapter is indexed, cited and deleted as its own document. The pipeline does not make
it: it indexes whatever files are in the folder it is given.

Run from the repo's root:
`uv run python examples/handbook/split_handbook_into_chapters.py`
"""

import re
from pathlib import Path

HERE = Path(__file__).parent
HANDBOOK = HERE / "employee-handbook-v1.1.md"
CHAPTERS = HERE / "chapters"
HANDBOOK_ID = "TVS-HB-001"

_FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_TOP_HEADING = re.compile(r"^# (.+)$", re.MULTILINE)
_NUMBERED = re.compile(r"^(\d+)\. (.+)$")


def split_into_chapters(text: str) -> list[tuple[str, str, str]]:
    """Give each top-level heading's id, file name and text, up to the next one."""
    body = _FRONT_MATTER.sub("", text, count=1)
    starts = [heading.start() for heading in _TOP_HEADING.finditer(body)]
    # The text before the first heading, the cover's page marker, goes with it.
    starts[0] = 0
    ends = [*starts[1:], len(body)]
    chapters = []
    for start, end in zip(starts, ends, strict=True):
        chapter = body[start:end].strip() + "\n"
        heading = _TOP_HEADING.search(chapter)
        assert heading is not None
        chapters.append((*_id_and_file_name(heading.group(1)), chapter))
    return chapters


def _id_and_file_name(heading: str) -> tuple[str, str]:
    """Name a chapter by its number, `ch05`, or else by its heading's words."""
    numbered = _NUMBERED.match(heading)
    if numbered is None:
        words = _words(heading)
        return f"{HANDBOOK_ID}-{words}", f"{words}.md"
    number = f"ch{int(numbered.group(1)):02d}"
    return f"{HANDBOOK_ID}-{number}", f"{number}-{_words(numbered.group(2))}.md"


def _words(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def main() -> None:
    """Replace the files of `chapters/` with the handbook's chapters."""
    # Read and split first, so a handbook that cannot be read leaves the old files.
    chapters = split_into_chapters(HANDBOOK.read_text(encoding="utf-8"))
    CHAPTERS.mkdir(exist_ok=True)
    # A chapter the handbook no longer has must not stay behind as a file.
    for old in CHAPTERS.glob("*.md"):
        old.unlink()
    for document_id, file_name, text in chapters:
        front_matter = f"---\ndocument_id: {document_id}\nsource: {HANDBOOK_ID}\n---\n\n"
        (CHAPTERS / file_name).write_text(front_matter + text, encoding="utf-8")
        print(f"{document_id}: {file_name}")


if __name__ == "__main__":
    main()
