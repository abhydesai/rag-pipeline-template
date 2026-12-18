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

## What it does

- **Documents by id.** Documents are split into chunks and stored in a retrieval
  service. Replacing or deleting a document by its id removes its old chunks, so the
  answers follow the documents as they are now.
- **Follow-up questions.** Given the earlier turns, a follow-up such as "And after five
  years?" is rewritten into a question that stands on its own before the search.
- **Answers with citations.** A model writes the answer from the chunks that fit the
  question, with a numbered citation for each passage used. Each citation is checked
  against the passages shown.
- **Abstention.** It returns no answer, with the reason, when no chunk scores high
  enough, when the model finds the passages do not hold the answer, or when the answer
  cites no passage.
- **Two services, not built here.** Search goes to the retrieval service and model calls
  to the LLM gateway, both templates of their own.
- **An evaluation** that measures retrieval apart from the answers, on an example
  handbook and its questions.
- **A command line**: `index`, `delete`, `chat` and `evaluate`.

It has no reranker and no HTTP server, and it loads only `.md` and
`.txt` files. The full list of what is left out is in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## Checks

The checks need `uv`, Node.js and `gitleaks`.

```sh
uv sync
uv run lefthook install
npm run check
```

`npm run check` runs the formatter, the linter, the type checker, the secret scan and
the tests. `docs/agents/CHECKS.md` describes them.

## Run it

The pipeline needs Python 3.12 or later, [uv](https://docs.astral.sh/uv/), and the two
services it calls, each running from its own repo. Both listen on port 8000 by default,
so the retrieval service is started here on port 8001.

1. Start the retrieval service, as the "Run it" section of
   [its README](https://github.com/abhydesai/retrieval-service-template#run-it)
   describes, with `--port 8001` added to its `uvicorn` command. No key is needed.
   The pipeline needs a version after 2026-12-05.1, which has the delete by a
   metadata filter.
2. Start the LLM gateway, as the "Start the gateway" section of
   [its README](https://github.com/abhydesai/llm-gateway-template#start-the-gateway)
   describes. In its `gateway.toml`, give the route `default` the model to use. The
   example was run with `openai/gpt-6-luna` through OpenRouter.
3. In this repo, copy the settings and fill them in. `.env` is git-ignored.

   ```sh
   uv sync
   cp .env.example .env
   ```

   | Setting | Value for the example |
   |---|---|
   | `RAG_RETRIEVAL_URL` | `http://127.0.0.1:8001` |
   | `RAG_COLLECTION` | `handbook` |
   | `RAG_GATEWAY_URL` | `http://127.0.0.1:8000` |
   | `RAG_GATEWAY_KEY` | The caller key set in the gateway's `.env` |
   | `RAG_MODEL` | `default` |
   | `RAG_MIN_SCORE` | `0.55` |
   | `RAG_TOP_K` | `5` |

4. Index the example's chapters, then ask questions. An empty line ends the chat.

   ```sh
   uv run --env-file .env python -m rag_pipeline index examples/handbook/chapters
   uv run --env-file .env python -m rag_pipeline chat
   ```

The two other commands run the evaluation and delete one document by its id. The
evaluation needs every chapter indexed, so it runs before the delete, and indexing the
folder again brings the deleted chapter back:

```sh
uv run --env-file .env python -m rag_pipeline evaluate \
  examples/handbook/eval_cases.jsonl examples/handbook/chapters
uv run --env-file .env python -m rag_pipeline delete TVS-HB-001-ch05
uv run --env-file .env python -m rag_pipeline index examples/handbook/chapters
```

## The example

The documents are a made-up company's employee handbook,
`examples/handbook/employee-handbook-v1.1.md`.
`examples/handbook/split_handbook_into_chapters.py` writes it as one file per chapter
into `examples/handbook/chapters/`, and each file is indexed as its own document. How
to cut one large file is a choice about that file, so it is made in the example's
script and not in the pipeline. `docs/spec/example-handbook.md` describes the handbook
and the evaluation's cases.

This chat follows the walkthrough of that spec. It asks about vacation, follows up,
asks a question off the handbook's topics, and asks one the handbook does not answer:

```text
> How many vacation days do new employees get?
Regular full-time employees on a 40-hour schedule earn vacation at a rate of 19 days (152 hours) per year before their fifth anniversary. It accrues over time; it is not given upfront as a full balance. [1]
  [1] TVS-HB-001-ch05, 5.2.1 Annual vacation entitlement (score 0.814)
> And after five years?
They earn 23 vacation days per year (184 hours) beginning on their fifth employment anniversary. [1]
  [1] TVS-HB-001-ch05, 5.2.1 Annual vacation entitlement (score 0.831)
> What is a good recipe for pizza dough?
No answer: no_passage_above_threshold.
> What is the current mileage reimbursement rate in dollars per mile?
No answer: answer_not_in_passages.
```

After `delete TVS-HB-001-ch05`, the vacation question gets `No answer:
answer_not_in_passages`, and a question on another chapter is still answered.

### The evaluation

The evaluation runs the 36 cases in `examples/handbook/eval_cases.jsonl` and scores
retrieval apart from the answers. The run of Dec 6 2026, with the settings above and
the retrieval service's embedding model, `BAAI/bge-small-en-v1.5`:

| Measure | Score |
|---|---|
| Recall at k | 1.000 |
| Mean reciprocal rank | 0.869 |
| Answered when answerable | 1.000 |
| Abstained when unanswerable | 0.875 |
| Answer correct | 1.000 |
| Citation correct | 1.000 |

Every answerable case found its passage and was answered with the required text and
a citation of a listed passage. One of the eight unanswerable cases was answered: asked
for the meal allowance in Japan, the model said the passages do not give it but cited
one, so the pipeline counted an answer.

`RAG_MIN_SCORE` has no default, because it depends on the documents and the embedding
model. It may be left out: every retrieved chunk then goes to the model, and no chunk
is dropped by its score. The report prints the highest score retrieved for each case,
and the threshold goes between the off-topic cases and the answered ones:

| Cases | Number | Highest score retrieved, lowest to highest |
|---|---|---|
| Off the handbook's topics | 3 | 0.427 to 0.438 |
| On its topics, not answered by it | 5 | 0.632 to 0.773 |
| Answerable | 28 | 0.663 to 0.927 |

The threshold of 0.55 stops the three off-topic cases. The five cases on the handbook's
topics that it does not answer score as high as answerable ones, so they pass the
threshold and the model has to decline them; it declined four. The threshold depends on
the documents and the embedding model, so for other documents, or another embedding
model, run `evaluate` with `RAG_MIN_SCORE=0` first and set it from the report.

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
under ids made from the document's id. Replacing a document deletes the chunks of its
earlier version and then writes the new ones, so a search never finds chunks of two
versions together.

A question is rewritten when it has earlier turns, searched for the top chunks, and
answered by the model from the chunks that clear a score threshold. The pipeline
abstains in three places: when no chunk clears the threshold, when the model finds the
passages do not hold the answer, and when the answer cites no passage that was shown.

The search is a vector search unless `RAG_SEARCH_MODE` is set to `bm25` or `hybrid`,
which search by words and suit names, codes and clause numbers. A threshold works on
vector scores only, so those two modes run without one, and `RAG_MIN_SCORE` set with
either is refused. Without a threshold, the pipeline abstains before the model call
only when the search returns no chunk, so a question off the documents' topics
usually costs a model call and is left to the model to decline.

Each part is described in `docs/SPEC.md`.

## Swap points

A swap point is a part with one built choice that someone starting from the template is
likely to replace.

| Swap point | What is built |
|---|---|
| The chunker | A cut at Markdown headings, then [Chonkie](https://github.com/feyninc/chonkie)'s recursive chunker inside a long section |
| The chunk store | A client of the retrieval service |
| The chat model | The OpenAI SDK pointed at the LLM gateway |
| The prompts | The rewrite instructions and the answer instructions |
| The answer scorer of the evaluation | A check that the answer holds the required text |
| The documents | A made-up company's employee handbook |

What the template leaves out, such as reranking and a check that a cited passage
supports its claim, is listed with where each would attach in the
["Not built" table of `docs/SPEC.md`](docs/SPEC.md#not-built-and-where-each-attaches).

## At scale

The pipeline keeps no state and leaves storage, search and model calls to its two
services, so the first break comes with the documents, not the load: the score threshold
is set by hand from the evaluation's cases, and once documents on other topics are
indexed, questions they do not answer can clear it with no error. The breaks that follow,
as documents, writers, questions and conversations grow, are listed in order with their
fix and where it attaches in
["At scale" in `docs/SPEC.md`](docs/SPEC.md#at-scale-what-breaks-first-and-where-the-fix-attaches).

## Files

| File | What it holds |
|---|---|
| `AGENTS.md` | How to work in this repo |
| `docs/SPEC.md` | How the system works, what is built and what is not |
| `docs/spec/pipeline.md` | The Python modules, the types, the functions and the rules the tests check |
| `docs/spec/example-handbook.md` | What the example's handbook and the evaluation's questions must contain |
| `docs/DECISIONS.md` | What was chosen and what was turned down |
| `docs/TECH_STACK.md` | The main technology choices |
| `rag_pipeline/` | The package: one module per part, named in `docs/spec/pipeline.md` |
| `examples/handbook/` | The example's handbook, its chapters, the script that cuts them and the evaluation's cases. Its `README.md` says how to credit them |
| `.env.example` | The names of what the pipeline reads from the environment |
| `CHANGELOG.md` | What changed in each version |
| `LICENSE` | The MIT license, for the code |
| `examples/handbook/LICENSE` | The CC BY 4.0 license, for the example's handbook and the evaluation's cases |
