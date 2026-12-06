# Spec

How the whole app works. Update it in the same change that alters how the app works.

## Keeping this file short

This file stays an overview that can be read in one sitting. When a section grows past
about a page, move its detail to `docs/spec/<area>.md` and leave here a short summary with
a link to that file. A reader starts here and opens only the area files the task needs.

## What each section holds

- "What the app does": what the app is, who it is for and what it does for them.
- "How it works": the main parts of the app and how they connect, with an architecture
  diagram of the app whose file is in `docs/images/`.
- "Areas": one entry per area, with a short summary and a link to its file in
  `docs/spec/` if it has one.

## What the app does

`rag-pipeline-template` answers questions from a set of documents. Its main idea is
grounded question answering: an answer comes from the documents as they are now, cites
the passages it rests on, and is declined when the passages do not hold it. Retrieval,
generation and abstention are how the pipeline does that. RAG stands for
retrieval-augmented generation.

The pipeline is a Python library with a command line. It does five things:

- It splits each document into chunks and stores them in a retrieval service.
- It replaces or deletes a document by its id, so the answers follow the documents.
- It takes a question with the earlier turns of the conversation, and rewrites a
  follow-up such as "And after five years?" into a question that stands on its own.
- It retrieves the chunks that fit the question and has a language model write an
  answer from them, with a numbered citation for each passage used.
- It abstains, which means it returns no answer and says why, when no chunk scores
  high enough, when the model finds the passages do not hold the answer, or when the
  answer cites no passage.

It does not store or search by itself, and it does not call a model provider. It calls
two services over HTTP: a retrieval service, which embeds, stores and searches text,
and an LLM gateway, which routes a chat request to a provider. Both exist as templates
of their own, `retrieval-service-template` and `llm-gateway-template`.

An evaluation runs a set of questions with expected results and measures retrieval
apart from the answers.

The project is a template. Someone starts from it and changes it for their own use, so
it builds little, puts each part that differs between uses behind a swap point, and
lists what it leaves out and where each would attach. A swap point is a part with one
built choice that someone starting from the template is likely to replace.

## What is built

Update this section in the change that builds a part.

- Built: the data types and the swap points' interfaces, the chunker that cuts at
  headings, indexing,
  replacing and deleting a document by its id, the clients of the retrieval service
  and the LLM gateway, the prompts, rewriting and answering a question, the
  evaluation, the settings, the loader of documents and the commands. The example:
  the handbook, the script that cuts it into chapters, the chapters and the 36
  evaluation cases, and the run against the two real services.
- Not built yet: the README.

## How it works

![The indexing path and the question path through the pipeline, the retrieval service and the LLM gateway](images/architecture.svg)

The pipeline keeps no state. The chunks are in the retrieval service, and the caller
keeps the conversation and sends the earlier turns with each question.

The path of one document, when it is indexed or replaced:

1. The chunker cuts the document's text into sections at its headings and splits a
   long section into chunks. Each chunk starts with its heading path and names its
   section in its metadata.
2. Each chunk gets the id `<document id>#<position>`, with the position as four
   digits, and the document's id and the position in its metadata.
3. One upsert writes the chunks to the retrieval service, which applies it whole or
   not at all. A chunk of an earlier version at the same position is overwritten.
4. One delete removes the ids from the new chunk count up to position 999. This
   removes what is left of a longer earlier version.

A document has at most 1,000 chunks, so each step is one request. Deleting a document
is one delete of all 1,000 possible ids.

The path of one question:

1. Rewrite. With no earlier turns the question is used as it is. With earlier turns,
   one call to the gateway rewrites the question so that it stands on its own.
2. Retrieve. The standalone question is searched in the retrieval service, in vector
   mode, for the top k chunks.
3. Threshold. The chunks whose score is at least the threshold are the passages. With
   no passages the pipeline abstains and makes no further call.
4. Generate. One call to the gateway sends the instructions, the passages numbered
   `[1]` to `[n]` and the standalone question. The earlier turns are not sent, so an
   earlier answer cannot act as a source.
5. Check. If the model's reply says the passages do not hold the answer, the pipeline
   abstains. A citation number that matches no passage is removed. If no citation is
   left, the pipeline abstains. Otherwise it returns the answer with one citation per
   number used, each built from the retrieved chunk.

Every result carries the standalone question, the chunks retrieved and the passages
that cleared the threshold, so a person or the evaluation can see what happened.

A failure of either service raises an error. It is never returned as an abstention.

### Where an abstention is decided

| Where | When | The reason returned |
|---|---|---|
| Before the model call | No chunk scores at least the threshold | `no_passage_above_threshold` |
| By the model | The passages are on the topic and do not hold the answer | `answer_not_in_passages` |
| After the model call | The answer cites no passage that was shown | `no_valid_citation` |

A score threshold alone does not catch a passage that is on the topic and lacks the
fact, so the model is also allowed to decline. A valid citation shows that the passage
was given to the model. It does not show that the passage supports the claim.

### The score threshold

The retrieval service searches in three modes, and their scores are on different
scales. A vector score is 1 minus the cosine distance. A hybrid score is the sum of
1 / (60 + rank) over the two rankings, so the first result scores about the same
whatever its relevance. The pipeline therefore searches in vector mode. The threshold
has no default: it is set from the scores the evaluation prints for the questions the
documents can and cannot answer.

### Swap points

| Swap point | What is built |
|---|---|
| The chunker | A cut at Markdown headings, then Chonkie's recursive chunker inside a long section, which splits at paragraphs, then sentences, up to a chunk size |
| The chunk store | A client of the retrieval service's HTTP interface |
| The chat model | The OpenAI SDK pointed at the LLM gateway |
| The prompts | The rewrite instructions and the answer instructions, kept as data |
| The answer scorer of the evaluation | A check that the answer holds the required text |
| The documents | A made-up company's employee handbook, in `examples/handbook/` |

## Features

| Feature | Kind |
|---|---|
| Splitting a document into chunks | Core |
| Indexing or replacing a document by its id, with the earlier version's chunks removed | Core |
| Deleting a document by its id | Core |
| A client of the retrieval service: upsert, delete and search in one collection | Core |
| A client of the LLM gateway through the OpenAI SDK | Core |
| Rewriting a follow-up into a standalone question, only when there are earlier turns | Core |
| Retrieval of the top k chunks with a score threshold | Core |
| An answer with numbered citations, each checked against the passages shown | Core |
| Abstention at three points, each with its own reason | Core |
| The evaluation: retrieval measured apart from the answers, with a scorer that can be swapped | Core |
| The example: the handbook and the evaluation's questions | Core |
| Settings from environment variables | Extra |
| A loader of `.md` and `.txt` files from a folder | Extra |
| Creating the collection when it is absent | Extra |
| A command line: `index`, `delete`, `chat` and `evaluate` | Extra |
| A check, before an evaluation, that each expected quote is in its document | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| Embedding, storage or search of the pipeline's own | Nowhere. They stay in the retrieval service |
| Search by words or hybrid search | The search mode of the chunk store, with another way to abstain, since their scores do not show relevance |
| Reranking | `answer_question`, between the threshold and the model call |
| Query expansion or several searches per question | `rewrite_question` |
| Metadata filters and access control per user | The search of the chunk store, which sends no filter |
| Chunking by meaning or with overlap | Another chunker |
| Loading PDF, HTML or DOCX files | `load_documents` |
| Syncing a folder: removing documents whose files are gone, skipping unchanged ones | The `index` command |
| A document of more than 1,000 chunks | `index_documents`, with a stored list of chunk ids per document |
| Two writers on one collection at once | A lock around `index_documents` |
| A check that a cited passage supports the claim | `answer_question`, after the citation check |
| An entailment model or a model as judge for answer correctness | The answer scorer of the evaluation |
| Setting the threshold automatically | `evaluate_pipeline`, from the scores it prints |
| Failing CI on the evaluation's scores | The `evaluate` command |
| A limit on the passages' size in the prompt | The prompt built in `answer_question` |
| Shortening or summarising a long conversation | `rewrite_question` |
| Storing conversations | The caller of `answer_question` |
| Streaming the answer | The chat model and the `chat` command. The gateway refuses a streamed request today |
| An HTTP server or a user interface | A wrapper around `answer_question` |
| Retries, backoff and caching | The two clients |
| Tracing and cost | The two clients |
| A defence against instructions written inside a document | The prompt built in `answer_question` |
| Several collections | The collection in the settings |

## Areas

- Pipeline: the modules, the types, the functions and the rules the tests check.
  `docs/spec/pipeline.md`.
- Example handbook: what the handbook and the evaluation's questions must contain. `docs/spec/example-handbook.md`.
