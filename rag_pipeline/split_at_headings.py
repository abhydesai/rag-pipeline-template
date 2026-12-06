"""The chunker: a text cut at its Markdown headings, and long sections split inside."""

import re
from collections.abc import Iterator, Mapping

from rag_pipeline.pipeline_types import ChunkText
from rag_pipeline.split_into_chunks import split_into_chunks

# An ATX heading, "## Title", indented by at most three spaces, with an optional
# closing run of "#".
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
# A code fence: a run of at least three "`" or "~", and the text after it.
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
# A section number at the start of a heading: "5.2.1 Title" or "5. Title".
_NUMBERED = re.compile(r"^(\d+(?:\.\d+)*)\.?[ \t]+(.+)$")
PATH_SEPARATOR = " > "


def split_at_headings(text: str, max_characters: int = 1200) -> list[ChunkText]:
    """Cut a text into sections at its headings, and split a long section inside."""
    pieces: list[ChunkText] = []
    for path, body in _sections(text):
        # Each chunk starts with its heading path, so that a search on a section's
        # name finds its text, and the chunk stays within the length.
        prefix = PATH_SEPARATOR.join(path)[-(max_characters // 4) :]
        room = max_characters - len(prefix) - 1 if prefix else max_characters
        metadata = _section_metadata(path[-1]) if path else {}
        for part in split_into_chunks(body, room):
            pieces.append(ChunkText(f"{prefix}\n{part}" if prefix else part, metadata))
    return pieces


def _sections(text: str) -> Iterator[tuple[tuple[str, ...], str]]:
    """Give each section's heading path, from the top level down, and its body."""
    path: list[tuple[int, str]] = []
    lines: list[str] = []
    fence: str | None = None  # the run that opened the code block the line is in
    for line in text.splitlines():
        fence = _fence_after(line, fence)
        heading = None if fence is not None else _HEADING.match(line)
        if heading is None:
            lines.append(line)
            continue
        yield tuple(title for _, title in path), "\n".join(lines)
        level = len(heading.group(1))
        path = [(at, title) for at, title in path if at < level]
        path.append((level, heading.group(2)))
        lines = []
    yield tuple(title for _, title in path), "\n".join(lines)


def _fence_after(line: str, fence: str | None) -> str | None:
    """Give the fence open after a line: a block is closed only by its own kind."""
    found = _FENCE.match(line)
    if found is None:
        return fence
    run, rest = found.groups()
    if fence is None:
        # A "`" run followed by text holding a "`" is inline code, not a fence.
        return None if run[0] == "`" and "`" in rest else run
    # A run of the same mark, at least as long, with nothing after it closes the
    # block, so a shorter fence shown inside a code example does not.
    closes = run[0] == fence[0] and len(run) >= len(fence) and not rest.strip()
    return None if closes else fence


def _section_metadata(heading: str) -> Mapping[str, str]:
    numbered = _NUMBERED.match(heading)
    if numbered is None:
        return {"section_title": heading}
    return {"section_number": numbered.group(1), "section_title": numbered.group(2)}
