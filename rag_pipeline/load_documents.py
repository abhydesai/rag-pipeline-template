"""The `.md` and `.txt` files of a folder as documents."""

from pathlib import Path

from rag_pipeline.pipeline_types import Document

DOCUMENT_ENDINGS = (".md", ".txt")


def load_documents(folder: Path) -> list[Document]:
    """Read each text file under a folder as a document named by its path inside it."""
    if not folder.is_dir():
        # rglob finds nothing under a missing folder, so a typo would index nothing.
        raise ValueError(f"{folder} is not a folder.")
    documents: dict[str, Document] = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix not in DOCUMENT_ENDINGS:
            continue
        document_id = path.relative_to(folder).with_suffix("").as_posix()
        if document_id in documents:
            # `guide.md` beside `guide.txt`: the second would replace the first's chunks.
            raise ValueError(
                f"Two files of {folder} give the document id {document_id!r}."
            )
        documents[document_id] = Document(
            document_id, path.read_text(encoding="utf-8"), {}
        )
    return list(documents.values())
