"""`index`, `delete`, `chat` and `evaluate` as commands."""

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from rag_pipeline.answer_question import answer_question
from rag_pipeline.evaluate_pipeline import (
    format_report,
    holds_required_text,
    load_eval_cases,
    quotes_not_in_documents,
    run_cases,
)
from rag_pipeline.gateway_chat_model import GatewayError
from rag_pipeline.index_documents import DocumentRejected, delete_document, index_document
from rag_pipeline.load_documents import DocumentsNotLoaded, load_documents
from rag_pipeline.pipeline_settings import (
    Settings,
    SettingsError,
    build_pipeline,
    build_store,
    load_settings,
)
from rag_pipeline.pipeline_types import Answer, Chunk, Turn
from rag_pipeline.retrieval_service_store import RetrievalServiceError
from rag_pipeline.split_at_headings import split_at_headings


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command, and return 1 with a message when it cannot be done."""
    arguments = _parser().parse_args(argv)
    try:
        settings = load_settings(os.environ)
        return arguments.run(arguments, settings)
    # Out of scope: an error that none of these names, such as a file that cannot be
    # read, ends the command with Python's own trace.
    except (
        SettingsError,
        DocumentsNotLoaded,
        DocumentRejected,
        RetrievalServiceError,
        GatewayError,
    ) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rag_pipeline", description=__doc__)
    commands = parser.add_subparsers(required=True)
    index = commands.add_parser("index", help="index every document of a folder")
    index.add_argument("folder", type=Path)
    index.set_defaults(run=_index)
    delete = commands.add_parser("delete", help="delete one document by its id")
    delete.add_argument("document_id")
    delete.set_defaults(run=_delete)
    chat = commands.add_parser("chat", help="ask questions from the terminal")
    chat.set_defaults(run=_chat)
    evaluate = commands.add_parser("evaluate", help="run the cases and print the report")
    evaluate.add_argument("cases", type=Path)
    evaluate.add_argument("folder", type=Path)
    evaluate.set_defaults(run=_evaluate)
    return parser


def _index(arguments: argparse.Namespace, settings: Settings) -> int:
    documents = load_documents(arguments.folder)
    store = build_store(settings)
    store.create_collection_if_absent()
    for document in documents:
        count = index_document(document, split_at_headings, store)
        print(f"{document.id}: {count} chunks")
    return 0


def _delete(arguments: argparse.Namespace, settings: Settings) -> int:
    existed = delete_document(arguments.document_id, build_store(settings))
    print("Deleted." if existed else "No chunk of that document was in the collection.")
    return 0


def _chat(arguments: argparse.Namespace, settings: Settings) -> int:
    pipeline = build_pipeline(settings)
    history: list[Turn] = []
    print("Ask a question. An empty line ends the chat.")
    while question := _read_line():
        answer = answer_question(question, history, pipeline)
        print(_shown(answer))
        if answer.text is not None:
            # An abstention is left out of the turns, so it cannot shape a rewrite.
            history += [Turn("user", question), Turn("assistant", answer.text)]
    return 0


def _read_line() -> str:
    try:
        return input("> ").strip()
    except EOFError:
        return ""


def _shown(answer: Answer) -> str:
    if answer.text is None:
        return f"No answer: {answer.abstention}."
    sources = [
        f"  [{citation.marker}] {_source_name(citation.source.chunk)}"
        f" (score {citation.source.score:.3f})"
        for citation in answer.citations
    ]
    return "\n".join([answer.text, *sources])


def _source_name(chunk: Chunk) -> str:
    """Name a chunk's document and, when the chunker gave one, its section."""
    keys = ("section_number", "section_title")
    section = " ".join(str(chunk.metadata[key]) for key in keys if key in chunk.metadata)
    return f"{chunk.document_id}, {section}" if section else chunk.document_id


def _evaluate(arguments: argparse.Namespace, settings: Settings) -> int:
    cases = load_eval_cases(arguments.cases)
    # First, so that cases that no longer fit the documents cannot give scores of
    # zero unnoticed.
    unfit = quotes_not_in_documents(cases, load_documents(arguments.folder))
    if unfit:
        print(
            "A quote of these cases is not in its document: " + ", ".join(unfit),
            file=sys.stderr,
        )
        return 1
    results = run_cases(cases, build_pipeline(settings))
    has_threshold = settings.min_score is not None
    print(format_report(results, holds_required_text, has_threshold=has_threshold))
    return 0
