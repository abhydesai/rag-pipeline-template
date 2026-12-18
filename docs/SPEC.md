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
  evaluation with its figure check, the settings, the loader of documents and the
  commands. The example:
  the handbook, the script that cuts it into chapters, the chapters and the 36
  evaluation cases, the run against the two real services, and the README.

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
3. One delete removes every chunk whose metadata holds the document's id, which is
   the earlier version.
4. One upsert writes the chunks to the retrieval service, which applies it whole or
   not at all.

A search never finds chunks of two versions of a document together. Between the delete
and the upsert the document is missing. If the upsert fails it stays missing, and
indexing the document again repairs it. A document has at most 1,000 chunks, so the
upsert is one request. Deleting a document is the same delete.

The path of one question:

1. Rewrite. With no earlier turns the question is used as it is. With earlier turns,
   one call to the gateway rewrites the question so that it stands on its own.
2. Retrieve. The standalone question is searched in the retrieval service for the top
   k chunks, in the search mode of the settings, which is vector mode when none is
   given.
3. Threshold. The chunks whose score is at least the threshold are the passages. With
   no threshold set, every chunk retrieved is a passage. With no passages the pipeline
   abstains and makes no further call.
4. Generate. One call to the gateway sends the instructions, the passages numbered
   `[1]` to `[n]` and the standalone question. The earlier turns are not sent, so an
   earlier answer cannot act as a source.
5. Check. If the model's reply says the passages do not hold the answer, the pipeline
   abstains. A citation number that matches no passage is removed. If no citation is
   left, the pipeline abstains. Otherwise it returns the answer with one citation per
   number used, each built from the retrieved chunk.

Every result carries the standalone question, the chunks retrieved and the passages
given to the model, so a person or the evaluation can see what happened.

A failure of either service raises an error. It is never returned as an abstention.

### Where an abstention is decided

| Where | When | The reason returned |
|---|---|---|
| Before the model call | No chunk scores at least the threshold, or the search returned no chunk | `no_passage_above_threshold` |
| By the model | The passages are on the topic and do not hold the answer | `answer_not_in_passages` |
| After the model call | The answer cites no passage that was shown | `no_valid_citation` |

A score threshold alone does not catch a passage that is on the topic and lacks the
fact, so the model is also allowed to decline. A valid citation shows that the passage
was given to the model. It does not show that the passage supports the claim.

### The search mode and the score threshold

`RAG_SEARCH_MODE` gives the mode the retrieval service searches in: `vector`, `bm25`
or `hybrid`, and `vector` when it is not given. Search by words, which `bm25` and
`hybrid` use, matters for names, codes and clause numbers.

The scores of the three modes are on different scales. A vector score is 1 minus the
cosine distance. A hybrid score is the sum of 1 / (60 + rank) over the two rankings,
so the first result scores about the same whatever its relevance, and a BM25 score has
no fixed scale. A threshold therefore applies to vector mode only, and
`RAG_MIN_SCORE` given with another mode is refused when the settings are read.

The threshold is optional and has no default. When it is set, it is set from the
scores the evaluation prints for the questions the documents can and cannot answer.
When `RAG_MIN_SCORE` is left out, every chunk retrieved is given to the model. The
pipeline then abstains before the model call only when the search returns no chunk,
which a search by words can do. The two later ways to abstain stay. A question off the
documents' topics therefore usually costs a model call and is left to the model to
decline.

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
| Retrieval of the top k chunks by vector search, by words or by both, with an optional score threshold in vector mode | Core |
| An answer with numbered citations, each checked against the passages shown | Core |
| Abstention at three points, each with its own reason | Core |
| The evaluation: retrieval measured apart from the answers, with a scorer that can be swapped | Core |
| The example: the handbook and the evaluation's questions | Core |
| Settings from environment variables | Extra |
| A loader of `.md` and `.txt` files from a folder | Extra |
| Creating the collection when it is absent | Extra |
| A command line: `index`, `delete`, `chat` and `evaluate` | Extra |
| A check, before an evaluation, that each expected quote is in its document | Extra |
| A score of the evaluation for the answers whose figures are all in the passages their sentences cite | Extra |

## Not built, and where each attaches

| Feature | Where it attaches |
|---|---|
| Embedding, storage or search of the pipeline's own | Nowhere. They stay in the retrieval service |
| Reranking | `answer_question`, between the threshold and the model call |
| Query expansion or several searches per question | `rewrite_question` |
| Metadata filters and access control per user | The search of the chunk store, which sends no filter |
| Chunking by meaning or with overlap | Another chunker |
| Loading PDF, HTML or DOCX files | `load_documents` |
| Syncing a folder: removing documents whose files are gone, skipping unchanged ones | The `index` command |
| A document of more than 1,000 chunks | `index_documents`, with more than one upsert per document |
| Two writers on one collection at once | A lock around `index_documents` |
| A check at answer time that a cited passage supports the claim. The evaluation scores an answer's figures against its cited passages, and nothing checks a claim in words | `answer_question`, after the citation check |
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

## At scale: what breaks first, and where the fix attaches

The pipeline is a Python library with a command line. It stores and searches nothing
itself and calls no model provider: it calls a retrieval service, which embeds, stores
and searches the chunks, and an LLM gateway, which routes model calls to a provider. A
break inside either service belongs to that service. One writer at a time indexes a
collection, and the score threshold below which the pipeline abstains is set by hand
from the evaluation's report. Each row below is a break that comes with growth, in the
order it comes, and the fix in this design.

| What breaks | What grows | The sign | The fix | Where it attaches |
|---|---|---|---|---|
| The threshold no longer separates the questions the documents answer from those they do not | Documents on topics the evaluation's cases do not cover. The threshold was set from those cases | No error. Questions the new documents do not answer get answers, or questions they do answer get `no_passage_above_threshold`. The report shows it only once its cases cover the new documents | Add cases for the new documents, run `evaluate` with `RAG_MIN_SCORE=0`, and set the threshold from the highest score per case in the report | `RAG_MIN_SCORE` and the cases file, with no change to the code |
| Every `index` run indexes the whole folder, and a removed file stays answerable | The documents in the folder, and how often they change or are removed. `index FOLDER` indexes every document on each run and deletes none | Each run takes as long as the whole folder, not the changes. An answer cites a document whose file is gone | Sync the folder: skip the documents that have not changed and delete those whose files are gone. Both need what the collection holds, read from the retrieval service rather than kept in a second store | The `index` command, `_index` in `command_line.py`. `ChunkStore` has `upsert`, `delete` and `search` only, so it gains a method that reads what the collection holds |
| A second writer leaves a document mixed with another version | Processes that index or delete in one collection at once, such as a person and a scheduled job | No error. Each writer deletes the document's chunks and then writes its own. When both deletes come before both upserts, the shorter version overwrites the first chunks of the longer one, and the rest of the longer one stays | A lock held across the delete and the upsert. One lock per document id is enough, since two documents never share a chunk id, and writers in separate processes need a lock they all see. Indexing the document again repairs it | Around `index_document` and `delete_document` in `index_documents.py` |
| A long document is refused | The length of one document. The commands' chunker makes chunks of at most 1,200 characters, and a document may have 1,000 | `DocumentRejected` before any call to the store, and `index` ends with status 1. The earlier version stays whole, and the folder's later documents are not indexed in that run | Cut the file into several documents before indexing | The documents, before `load_documents`, as `examples/handbook/split_handbook_into_chapters.py` cuts the handbook into chapters. No change to the pipeline |
| The chunk that answers drops out of the top k | Documents with passages close to each other in meaning, all competing for `RAG_TOP_K` places in a vector search | `recall_at_k` and `mean_reciprocal_rank` fall in the report. In use, `answer_not_in_passages` on questions the documents answer | Raise `RAG_TOP_K`, which takes 1 to 100. Then rerank the chunks that clear the threshold and send the best to the model | `RAG_TOP_K`, then reranking in `answer_question`, between the threshold and the model call |
| The answer call grows with k | `RAG_TOP_K`, raised for the row above. The answer call holds every chunk that clears the threshold, up to `RAG_TOP_K` chunks of up to 1,200 characters each | Answer calls get slower and dearer, then `GatewayError` once a request passes the model's input limit | A limit on the passages' size in the prompt | Where the prompt is built in `answer_question.py`, `_passages_and_question` |
| A failure that a second try would pass reaches the caller | Questions per second, and the documents in one `index` run. A question makes up to three calls, one search and up to two gateway calls, all as one caller of the gateway, under `RAG_GATEWAY_KEY`. Neither client retries | `RetrievalServiceError` or `GatewayError`, never an abstention. The command ends with status 1, and `index` stops at that document | Retries with backoff. An upsert goes by chunk id and a delete by document id, so a repeated call leaves the same state. The gateway already retries a provider, so a retry here covers a failure of the gateway or the retrieval service itself | The two clients, `RetrievalServiceStore` and `GatewayChatModel`, or a new implementation of `ChunkStore` and `ChatModel` that wraps them |
| A long conversation makes every follow-up slower, then fails | The turns of one conversation. The `chat` command keeps every answered turn, and `rewrite_question` sends them all | Each follow-up's rewrite call is slower and dearer than the last, then `GatewayError` on every later turn once the turns pass the model's input limit | Send the rewrite only the recent turns, or shorten or summarise the older ones. The answer call does not get the turns, so it is unchanged | `rewrite_question`, where the turns are joined into the request. The caller keeps the conversation, so the `chat` command, `_chat` in `command_line.py`, can also send fewer |

The first break comes with the first documents on a topic the evaluation's cases do not
cover, at any load, since the threshold was set from those cases. The rows that change
the code around the swap points are the folder sync, which also adds a method to
`ChunkStore`, the lock for a second writer, reranking, the limit on the prompt and the
shortening of a long conversation. The others are a setting, the cases, the documents or
a new implementation of a swap point.

## Areas

- Pipeline: the modules, the types, the functions and the rules the tests check.
  `docs/spec/pipeline.md`.
- Example handbook: what the handbook and the evaluation's questions must contain. `docs/spec/example-handbook.md`.
