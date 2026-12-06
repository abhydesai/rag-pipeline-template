# RAG pipeline template

A small project to start from when answering questions from a set of documents with a
language model. RAG stands for retrieval-augmented generation.

Its main idea is grounded question answering: an answer comes from the documents as
they are now, cites the passages it rests on, and is declined when the passages do not
hold it. The pipeline splits documents into chunks, retrieves the chunks that fit a
question, has a model write an answer from them with citations, and abstains when the
documents do not hold the answer. It takes follow-up questions: the caller sends the
earlier turns, and the pipeline rewrites "And after five years?" into a question that
stands on its own before it searches.

It is a template, not a finished product. It builds the least that makes the system
work, puts each part that differs between uses behind a swap point, and lists what it
leaves out and where each would attach.

## Status

Everything in the package is built: indexing, answering, the evaluation and the
commands. The example's documents are not written yet, and nothing has been run against
the two real services. `docs/SPEC.md` describes the project, and
`docs/work/build-the-template.md` holds the build steps. This README gains the commands
and the setup with the example.

## Checks

The checks need `uv`, Node.js and `gitleaks`.

```sh
uv sync
uv run lefthook install
npm run check
```

`npm run check` runs the formatter, the linter, the type checker, the secret scan and
the tests. `docs/agents/CHECKS.md` describes them.

## How it works

![The indexing path and the question path through the pipeline, the retrieval service and the LLM gateway](docs/images/architecture.svg)

The pipeline is a Python library with a command line. It does not store or search by
itself, and it does not call a model provider. It calls two services over HTTP, each a
template of its own:

- [retrieval-service-template](https://github.com/abhydesai/retrieval-service-template)
  embeds, stores and searches the chunks.
- [llm-gateway-template](https://github.com/abhydesai/llm-gateway-template) routes the
  model calls to a provider.

A document is split into chunks, and the chunks are written to the retrieval service
under ids made from the document's id. Replacing a document overwrites its chunks and
removes what is left of a longer earlier version.

A question is rewritten when it has earlier turns, searched for the top chunks, and
answered by the model from the chunks that clear a score threshold. The pipeline
abstains in three places: when no chunk clears the threshold, when the model finds the
passages do not hold the answer, and when the answer cites no passage that was shown.

Each part is described in `docs/SPEC.md`.

## Swap points

A swap point is a part with one built choice that someone starting from the template is
likely to replace.

| Swap point | What is built |
|---|---|
| The chunker | [Chonkie](https://github.com/feyninc/chonkie)'s recursive chunker |
| The chunk store | A client of the retrieval service |
| The chat model | The OpenAI SDK pointed at the LLM gateway |
| The prompts | The rewrite instructions and the answer instructions |
| The answer scorer of the evaluation | A check that the answer holds the required text |
| The documents | A made-up company's employee handbook |

What the template leaves out, such as reranking and a check that a cited passage
supports its claim, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the system works, what is built and what is not |
| `docs/spec/pipeline.md` | The Python modules, the types, the functions and the rules the tests check |
| `docs/spec/example-handbook.md` | What the example's handbook and the evaluation's questions must contain |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `docs/work/build-the-template.md` | The build steps |
| `.env.example` | The names of what the pipeline reads from the environment |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license |
