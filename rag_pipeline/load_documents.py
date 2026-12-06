"""The `.md` and `.txt` files of a folder as documents."""

import re
from pathlib import Path

from rag_pipeline.pipeline_types import Document

DOCUMENT_ENDINGS = (".md", ".txt")
# The block between a "---" line at the start and the next "---" line, which may be
# empty.
_FRONT_MATTER = re.compile(r"\A---\n(.*?)^---[ \t]*(?:\n|\Z)", re.DOTALL | re.MULTILINE)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


class DocumentsNotLoaded(ValueError):
    """The folder is not one, or two of its files give one document id."""


def load_documents(folder: Path) -> list[Document]:
    """Read each text file under a folder as a document, without front matter."""
    if not folder.is_dir():
        # rglob finds nothing under a missing folder, so a typo would index nothing.
        raise DocumentsNotLoaded(f"{folder} is not a folder.")
    documents: dict[str, Document] = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix not in DOCUMENT_ENDINGS:
            continue
        document = _read_document(path, folder)
        if document.id in documents:
            # Two versions of one document: the second would replace the first's chunks.
            raise DocumentsNotLoaded(
                f"Two files of {folder} give the document id {document.id!r}."
            )
        documents[document.id] = document
    return list(documents.values())


def _read_document(path: Path, folder: Path) -> Document:
    """Take the id from front matter, else from the path, and drop HTML comments."""
    # read_text turns "\r\n" into "\n", so the patterns need only "\n".
    text = path.read_text(encoding="utf-8")
    document_id = path.relative_to(folder).with_suffix("").as_posix()
    front_matter = _FRONT_MATTER.match(text)
    if front_matter is not None:
        document_id = _front_matter_id(front_matter.group(1)) or document_id
        text = text[front_matter.end() :]
    # A comment, such as a page marker, holds nothing a reader of the text sees.
    return Document(document_id, _HTML_COMMENT.sub("", text), {})


def _front_matter_id(front_matter: str) -> str | None:
    for line in front_matter.splitlines():
        key, colon, value = line.partition(":")
        if colon and key.strip() == "document_id":
            return _scalar(value.strip()) or None
    return None


def _scalar(value: str) -> str:
    """Read a front-matter value: the text inside its quotes, or before a comment."""
    if value[:1] in ("'", '"'):
        return value[1:].split(value[0], 1)[0]
    # As in YAML, " #" starts a comment, and "#" inside a word does not.
    return re.split(r"[ \t]#", value, maxsplit=1)[0].strip()
