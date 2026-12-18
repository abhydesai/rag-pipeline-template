# Tech stack

The main technology choices for this repo: one line per choice, saying what it is and why
it was chosen, for example the language and framework of the frontend and of the backend,
the database, and where the app is hosted. The dependency files list every package, so
this file lists only the choices a change should not go against. The test, lint and format
tools are in `docs/agents/CHECKS.md`.

Update it in the same change that adds or replaces a choice.

## Choices

- Python 3.12 for the library and the command line.
- No pipeline framework. The steps of the pipeline are plain functions, so a person
  reads the whole path of a question in one file.
- Chonkie for chunking. It is a small library that only chunks, and its recursive
  chunker splits at paragraphs and then sentences.
- The OpenAI SDK for Python as the client of the LLM gateway. The gateway speaks the
  OpenAI chat format, and the SDK is the client a production caller of such a server
  uses.
- `httpx2` for the client of the retrieval service. The OpenAI SDK already installs
  it, and its mock transport lets the tests run without a connection.
- The retrieval service and the LLM gateway, each its own template and its own process.
  The pipeline calls both over HTTP and holds no embedding, storage, search or provider
  code.
- Vector search with a score threshold when no other is set. The search mode is a
  setting and the threshold is optional. A hybrid or BM25 score does not show
  relevance, so a threshold is refused with those modes.
- Dataclasses and `typing.Protocol` from the standard library for the types and the
  swap points.
- Markdown files for the documents and a JSONL file for the evaluation's cases. Both
  read well in a diff and need no parser.
- `uv` to run the commands and the tests. It is the Python tool in
  `docs/agents/CHECKS.md`.
- pytest, `ruff` and `ty` for the checks, as `docs/agents/CHECKS.md` gives for a Python
  backend. This repo has no frontend, so it sets up only that half.
- `npm run check` to run the checks, with `lefthook` for the pre-commit hook, as
  `docs/agents/CHECKS.md` names them. Node.js is needed for the checks only.
