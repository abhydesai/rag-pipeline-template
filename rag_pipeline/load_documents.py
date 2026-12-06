"""The `.md` and `.txt` files of a folder as documents."""

from pathlib import Path

from rag_pipeline.pipeline_types import Document

DOCUMENT_ENDINGS = (".md", ".txt")


def load_documents(folder: Path) -> list[Document]:
    """Read each text file under a folder as a document named by its path inside it."""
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
        documents[document_id] = Document(document_id, path.read_text(), {})
    return list(documents.values())
