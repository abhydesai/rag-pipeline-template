# Pipeline

The Python code of the project: the modules, the types, the functions and the rules the
tests check. `docs/SPEC.md` is the overview.

The tests run with neither service running and without a key. They use an in-memory
chunk store and a chat model that answers from a script, both in `tests/`, and give the
two clients an HTTP transport that answers from a script written in the test. No test
opens a connection.

## Modules

The package is `rag_pipeline`.

| Module | What it holds |
|---|---|
| `pipeline_types.py` | The data types and the swap points' interfaces |
| `split_at_headings.py` | The chunker: a text cut into sections at its Markdown headings |
| `split_into_chunks.py` | The splitter of a long section, built on Chonkie's recursive chunker |
| `index_documents.py` | Indexing, replacing and deleting a document by its id. The only module that holds the chunk id scheme |
| `retrieval_service_store.py` | The chunk store over the retrieval service's HTTP interface |
| `gateway_chat_model.py` | The chat model over the LLM gateway, through the OpenAI SDK |
| `prompts.py` | The rewrite instructions and the answer instructions, as data |
| `rewrite_question.py` | A follow-up and the earlier turns into a standalone question |
| `answer_question.py` | The path of one question: rewrite, retrieve, threshold, generate, check |
| `read_figures.py` | The numbers written in digits in a text, each with its value |
| `check_figures.py` | The figures of an answer that no passage cited in their sentence holds |
| `evaluate_pipeline.py` | The evaluation: the cases, the run, the two sets of scores and the scorer |
| `load_documents.py` | The `.md` and `.txt` files of a folder as documents |
| `pipeline_settings.py` | The settings read from the environment, and the pipeline built from them |
| `command_line.py` | `index`, `delete`, `chat` and `evaluate` as commands |

## Types and swap points

```python
@dataclass(frozen=True)
class Document:
    id: str  # not empty, and holds no "#"
    text: str
    metadata: Mapping[str, str]  # may not use "document_id" or "chunk_index"


@dataclass(frozen=True)
class ChunkText:
    text: str
    metadata: Mapping[str, str]  # such as the section the text comes from


@dataclass(frozen=True)
class Chunk:
    id: str  # f"{document_id}#{index:04d}"
    document_id: str
    index: int
    text: str
    metadata: Mapping[str, str | int]


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    score: float


@dataclass(frozen=True)
class Turn:
    role: Literal["user", "assistant"]
    text: str


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Citation:
    marker: int  # the n of "[n]" in the answer's text
    source: RetrievedChunk


class Abstention(StrEnum):
    NO_PASSAGE_ABOVE_THRESHOLD = "no_passage_above_threshold"
    ANSWER_NOT_IN_PASSAGES = "answer_not_in_passages"
    NO_VALID_CITATION = "no_valid_citation"


@dataclass(frozen=True)
class Answer:
    question: str
    standalone_question: str
    retrieved: tuple[RetrievedChunk, ...]  # the top k, as the store returned them
    # Those with a score of at least min_score, or all of them with no threshold.
    passages: tuple[RetrievedChunk, ...]
    text: str | None  # None when the pipeline abstained
    citations: tuple[Citation, ...]
    abstention: Abstention | None


@dataclass(frozen=True)
class Prompts:
    rewrite_instructions: str
    answer_instructions: str


class Chunker(Protocol):
    def __call__(self, text: str) -> list[ChunkText]: ...


class ChunkStore(Protocol):
    def upsert(self, chunks: Sequence[Chunk]) -> None: ...
    def delete(self, document_id: str) -> int: ...
    def search(self, query: str, k: int) -> list[RetrievedChunk]: ...


class ChatModel(Protocol):
    def complete(self, messages: Sequence[ChatMessage]) -> str: ...


@dataclass(frozen=True)
class Pipeline:
    store: ChunkStore
    model: ChatModel
    prompts: Prompts
    top_k: int
    min_score: float | None  # None means no threshold
```

`Chunker`, `ChunkStore` and `ChatModel` are the interfaces of three swap points.
`Prompts` is data. The answer scorer is with the evaluation below.

## Chunking and indexing

```python
def split_at_headings(text: str, max_characters: int = 1200) -> list[ChunkText]: ...
def split_into_chunks(text: str, max_characters: int = 1200) -> list[str]: ...


MAX_CHUNKS_PER_DOCUMENT = 1000


class DocumentRejected(ValueError): ...


def chunk_id(document_id: str, index: int) -> str: ...
def index_document(document: Document, chunker: Chunker, store: ChunkStore) -> int: ...
def delete_document(document_id: str, store: ChunkStore) -> bool: ...
```

- `split_at_headings` is the chunker the commands use. It cuts a text into sections at
  its Markdown headings (`#` to `######`, indented by at most three spaces), and a
  line inside a code block is not a heading. A code block is closed only by a fence of
  its own mark, at least as long, with nothing after it. Each chunk's text starts with
  its heading path, the headings from the top level down joined by ` > `, such as
  `5. Leave > Vacation > 5.2.1 Annual entitlement`, then a new line and the section's
  text. The metadata holds `section_title`, and
  `section_number` when the heading starts with one, such as `5.2.1`.
- A section longer than the chunk size is split by `split_into_chunks`, with room left
  for the heading path, and each part starts with the path. A heading path longer than
  a quarter of the chunk size keeps its end. A section with no text gives no chunk.
- A text without headings is one section with no path and no metadata, so its chunks
  are those of `split_into_chunks`. One long file, many files with headings and plain
  files therefore go through the same code, and another chunker, such as one for PDF
  pages, is swapped in at `Chunker`.
- `split_into_chunks` calls Chonkie's recursive chunker, which splits at paragraphs,
  then at sentences, and packs the pieces up to the chunk size without overlap. It is
  given the `character` tokenizer, so the chunk size is a count of characters, and its
  default rules, with its minimum chunk length set to 1, because the default of 24
  cuts inside a word after a short sentence. Each chunk has the white space at its ends
  removed, and a chunk of white space alone is dropped.
- The chunker returns texts with metadata, and `index_document` gives them their ids.
  A chunk's metadata is the document's, then the chunker's, then `document_id` and
  `chunk_index`, so a chunker cannot replace the two. A chunker that
  someone swaps in therefore cannot change the `document_id` that deletion goes by.
- `ChunkStore.delete` takes a document's id, removes every chunk of that document and
  returns how many there were. `RetrievalServiceStore` sends it as one delete with the
  filter `{"document_id": <the document's id>}`.
- `index_document` rejects a document before any call to the store, then sends one
  delete of the document's chunks, then one upsert of every chunk. It returns the
  number of chunks written.
- The delete comes first, so a search never finds chunks of two versions of a
  document together. Between the delete and the upsert the document is missing. If
  the upsert fails it stays missing, and running `index_document` again repairs it.
- A document has at most 1,000 chunks, so the upsert is one request, which the
  retrieval service applies whole or not at all.
- `delete_document` sends the same delete and returns whether any chunk existed.
- A document is indexed by one writer at a time. Two writers on one collection at once
  are not built.

## The two clients

```python
SearchMode = Literal["vector", "bm25", "hybrid"]


class RetrievalServiceError(RuntimeError): ...


class RetrievalServiceStore:  # a ChunkStore
    def __init__(
        self, http: httpx2.Client, collection: str, search_mode: SearchMode = "vector"
    ) -> None: ...
    def create_collection_if_absent(self) -> None: ...
    def upsert(self, chunks: Sequence[Chunk]) -> None: ...
    def delete(self, document_id: str) -> int: ...
    def search(self, query: str, k: int) -> list[RetrievedChunk]: ...


class GatewayError(RuntimeError): ...


class GatewayChatModel:  # a ChatModel
    def __init__(self, client: OpenAI, model: str) -> None: ...
    def complete(self, messages: Sequence[ChatMessage]) -> str: ...
```

- A chunk is one document of the retrieval service: its `id` is the chunk's id, its
  `text` the chunk's text, and its `metadata` the document's metadata with
  `document_id` and `chunk_index` added.
- A search sends the query, `mode` as the store's search mode, `k`, `include_metadata` as true, and
  `number_guard` and `name_guard` as `off`, with no filter. The guards drop a passage
  whose numbers or names differ from the question's, and such a passage is often the
  one that answers it.
- `GatewayChatModel` sends `model`, `messages` and a `temperature` of 0, and no other
  field, because the gateway refuses a field it does not support. The SDK's own
  retries are set to zero. It returns the content of the first choice.
- The gateway's key is sent in the `Authorization` header by the SDK.
- A reply that is not a success, a timeout or a body of another shape raises
  `RetrievalServiceError` or `GatewayError`.

## Rewriting and answering

```python
def rewrite_question(
    question: str, history: Sequence[Turn], model: ChatModel, prompts: Prompts
) -> str: ...


NOT_IN_PASSAGES = "NOT_IN_PASSAGES"


def answer_question(
    question: str, history: Sequence[Turn], pipeline: Pipeline
) -> Answer: ...
```

- `rewrite_question` returns the question as it is when the history is empty, and
  makes no model call. With a history it sends the rewrite instructions, the turns and
  the question in one call. An empty reply falls back to the question as it is.
- The answer call sends the answer instructions, the passages numbered `[1]` to `[n]`
  and the standalone question. The instructions say to answer only from the passages,
  to put the number of a passage after each statement taken from it, and to reply with
  `NOT_IN_PASSAGES` alone when the passages do not hold the answer.
- `NOT_IN_PASSAGES` is defined in `prompts.py`, where the answer instructions name
  it, and `answer_question.py` reads it from there.
- A marker is `[n]` with one number. A number outside 1 to n is removed with the
  white space before it. The citations are in the order of their numbers, one per
  number used.
- The answer's format comes from the prompt. The gateway refuses a request that asks
  for JSON output.

## The figure check

A valid citation shows that a passage was given to the model, and not that the passage
supports the claim. The figure check names each number of an answer that is in no
passage its sentence cites. It makes no model call. The evaluation calls it, and
`answer_question` does not.

```python
# read_figures.py
@dataclass(frozen=True)
class Figure:
    written: str  # as in the text, such as "1,299"
    value: Decimal


def read_figures(text: str) -> list[Figure]: ...


# check_figures.py
@dataclass(frozen=True)
class UnsupportedFigure:
    written: str
    sentence: str  # the sentence of the answer that holds it


def unsupported_figures(
    answer_text: str, citations: Sequence[Citation], questions: Sequence[str]
) -> tuple[UnsupportedFigure, ...]: ...
```

A figure is a number written in digits. `read_figures` reads an answer, a passage and a
question the same way.

| Text | Read as |
|---|---|
| `19 days`, `19.0 days` | 19 |
| `1,299` | 1299 |
| `.5 hours` | 0.5 |
| `$1,500`, `50%` | 1500, 50 |
| `90-day` | 90 |
| `9:00` | 9 and 0 |
| `[2]`, a citation marker | Not read |
| `5.2.1`, a number with two or more dots, such as a section number | Not read |
| `1.` or `2)` at the start of a line with text after it, a list number, also when a marker stands between the two | Not read |
| `two weeks` | Not read |

Two figures match when their values are equal. There is no tolerance and no unit
conversion, because the model writes the answer from the passage.

The answer is split into sentences at a full stop, question mark or exclamation mark
followed by white space, and at line breaks. A marker written after the full stop on
its line, or alone on the next line, belongs to the sentence before it. A marker after
a blank line, or at the start of a line with text after it, belongs to the sentence
that follows. The full stop of an abbreviation of single letters, such as `a.m.`, ends
a sentence only before a marker, a capital letter or the end of the answer, so the
first time of `10:00 a.m. to 5:00 p.m. [1]` stays with its marker.

| The sentence | Its figures must be in |
|---|---|
| Has one or more markers | One of the passages it cites |
| Has no marker | One of the passages the answer cites |

- A figure that is in one of the questions given is supported in every sentence. The
  caller gives the question and the standalone question, so an answer to "Are the 48
  sick hours included in my 19 vacation days?" may repeat 19 when its passage does not
  hold it.
- The check names some right figures and misses some wrong ones, and no rule for the
  cut removes both. The cut into sentences covers an answer written as the prompt
  asks, with a marker after each statement. In another layout, such as a marker alone
  on a line after a blank line, a figure can be checked against every cited passage.
- A figure the model works out, such as a sum of two cited figures, is named as
  unsupported.
- A figure of the passage attached to the wrong item is not named.
- A number written in words is not read, in the answer or in the passage.

## The evaluation

```python
@dataclass(frozen=True)
class RelevantPassage:
    document_id: str
    quote: str  # a short phrase copied from one paragraph


@dataclass(frozen=True)
class RelevantFact:
    passages: tuple[RelevantPassage, ...]  # each passage that states the fact


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    history: tuple[Turn, ...]
    relevant: tuple[RelevantFact, ...]  # empty means the pipeline must abstain
    required_text: tuple[str, ...]


class AnswerScorer(Protocol):
    def __call__(self, answer_text: str, case: EvalCase) -> bool: ...


def holds_required_text(answer_text: str, case: EvalCase) -> bool: ...


@dataclass(frozen=True)
class CaseResult:
    case: EvalCase
    answer: Answer


@dataclass(frozen=True)
class RetrievalScores:
    recall_at_k: float | None
    mean_reciprocal_rank: float | None
    stopped_at_threshold: float | None


@dataclass(frozen=True)
class AnswerScores:
    answered_when_answerable: float | None
    abstained_when_unanswerable: float | None
    answer_correct: float | None
    citation_correct: float | None
    figures_supported: float | None


def load_eval_cases(path: Path) -> list[EvalCase]: ...
def quotes_not_in_documents(
    cases: Sequence[EvalCase], documents: Sequence[Document]
) -> list[str]: ...
def run_cases(cases: Sequence[EvalCase], pipeline: Pipeline) -> list[CaseResult]: ...
def score_retrieval(results: Sequence[CaseResult]) -> RetrievalScores: ...
def score_answers(
    results: Sequence[CaseResult], scorer: AnswerScorer
) -> AnswerScores: ...
def format_report(
    results: Sequence[CaseResult], scorer: AnswerScorer, *, has_threshold: bool = True
) -> str: ...
```

A case is answerable when it has at least one relevant fact. A fact the documents
state in more than one place lists each place, and a chunk that matches any of them
matches the fact. In the cases file such a fact is `{"any_of": [passage, ...]}`; a fact
stated once is the passage itself. A chunk matches a passage when their document ids
are equal and the chunk's text holds the quote, with case and runs of white space
ignored. A document id with a quote is used, and not a chunk id, because chunk ids
change with the chunker.

| Score | Over | What it is |
|---|---|---|
| `recall_at_k` | Answerable cases | The mean share of a case's relevant facts matched by a chunk among the top k retrieved |
| `mean_reciprocal_rank` | Answerable cases | The mean of 1 / rank of the first matching chunk among the top k, or 0 when there is none |
| `stopped_at_threshold` | Unanswerable cases | The share with no passage over the threshold. The report leaves it out when no threshold is set |
| `answered_when_answerable` | Answerable cases | The share that got an answer |
| `abstained_when_unanswerable` | Unanswerable cases | The share that got an abstention |
| `answer_correct` | Answerable cases | The share the scorer accepts. An abstention counts as wrong |
| `citation_correct` | Answerable cases that got an answer | The share with at least one citation that matches a relevant fact |
| `figures_supported` | Cases that got an answer, answerable or not | The share with no figure that the figure check names |

- The retrieval scores are computed from the chunks retrieved, before the threshold and
  the model. The answer scores are computed from the answers. One run gives both.
- `holds_required_text` accepts an answer that holds every string of the case's
  required text, with case ignored. It is the one scorer built. `load_eval_cases`
  refuses a case with a relevant fact and no required text, which this scorer would
  accept with any answer.
- A score over no cases is `None`.
- The report gives the two sets of scores and, per case, the highest score retrieved.
  The threshold is set from those. `format_report` takes `has_threshold`: when it is
  false the report leaves out `stopped_at_threshold`, which then measures no
  threshold. It is true when not given.
- The report lists each figure the figure check names, with its case, its sentence and
  whether the scorer accepted the answer. For a case the documents cannot answer, the
  line says that in place of a verdict. The scorer is asked once for each answer, and
  the report's lines use the verdicts the scores counted. A figure named in an answer the scorer
  accepted is the place to look for a right answer the check marks wrongly. The check
  is given the question and the standalone question.
- `quotes_not_in_documents` names each case with a quote that is not in its document.
  The `evaluate` command runs it first and stops when it names any, so a set of cases
  that no longer fits the documents cannot give scores of zero unnoticed.

## Settings and commands

```python
@dataclass(frozen=True)
class Settings:
    retrieval_url: str
    collection: str
    gateway_url: str
    gateway_key: str
    model: str
    search_mode: SearchMode  # "vector" when not given
    min_score: float | None  # None means no threshold; given only in vector mode
    top_k: int  # 1 to 100, and 5 when not given


class SettingsError(ValueError): ...


def load_settings(environ: Mapping[str, str]) -> Settings: ...
def build_pipeline(settings: Settings) -> Pipeline: ...


class DocumentsNotLoaded(ValueError): ...


def load_documents(folder: Path) -> list[Document]: ...
```

| Variable | What it is |
|---|---|
| `RAG_RETRIEVAL_URL` | The address of the retrieval service |
| `RAG_COLLECTION` | The collection the chunks are kept in |
| `RAG_GATEWAY_URL` | The address of the LLM gateway |
| `RAG_GATEWAY_KEY` | The caller's key at the gateway |
| `RAG_MODEL` | The model name the gateway routes |
| `RAG_SEARCH_MODE` | The search mode: `vector`, `bm25` or `hybrid`. `vector` when not given |
| `RAG_MIN_SCORE` | The score threshold. It may be left out, and is refused with a mode other than `vector` |
| `RAG_TOP_K` | How many chunks are retrieved |

| Command | What it does |
|---|---|
| `index FOLDER` | Creates the collection when it is absent, and indexes every document of the folder |
| `delete ID` | Deletes one document |
| `chat` | Reads questions from the terminal and keeps the turns in memory for the follow-ups |
| `evaluate CASES FOLDER` | Runs the cases against the pipeline and prints the report |

`load_documents` reads the `.md` and `.txt` files under a folder, as UTF-8. A
document's id is the `document_id` of the file's front matter, the block between two
`---` lines at its start, which may be empty, and otherwise the file's path inside the
folder without its ending. The id may be quoted, and a ` #` after it starts a comment.
The front matter and HTML comments, such as page markers, are left out of the text.
Two files that give one id, such as two versions of one document, are refused with
`DocumentsNotLoaded`, and so is a path that is not a folder.

- The commands run as `python -m rag_pipeline`. They read the settings from the
  environment and do not read `.env` themselves: `uv run --env-file .env` loads it.
- `build_store(settings)` in `pipeline_settings.py` builds the chunk store alone.
  `index` and `delete` use it, and `build_pipeline` builds the rest on it.
- The client of the retrieval service has a timeout of 60 seconds, and the client of
  the gateway one of 120. A timeout applies to connecting and to each read, not to the
  whole request.
- `chat` shows each citation as its document id and, when the chunk has one, its
  section, such as `[1] TVS-HB-001, 5.2.1 Annual vacation entitlement`.
- `chat` keeps a question and its answer as turns. A question that got an abstention
  is left out of the turns.
- A command that fails on a setting, a folder that cannot be loaded, a rejected
  document or either service prints the
  error and ends with status 1.

## Rules

Each rule is checked by one or more tests.

1. Every chunk is at most `max_characters` long, the chunks are in the document's
   order, and together they hold every character of the document that is not white
   space.
2. Chunk ids are `<document id>#<position>` with the position as four digits, in
   order from 0, and each chunk's metadata holds `document_id` and `chunk_index`. The
   chunker's metadata is kept and cannot replace those two.
3. A document with an empty id, a `#` in its id, a reserved metadata key, no chunks or
   more than 1,000 chunks is rejected with `DocumentRejected` before any call to the
   store.
4. After a document is indexed again with fewer chunks, the store holds exactly the
   new chunks of that document, and the other documents are unchanged. The delete is
   sent before the upsert. After a failed upsert the document is missing, and indexing
   it again leaves exactly the new chunks.
5. Indexing the same document twice leaves the store's contents the same.
6. `delete_document` removes every chunk of that document and no other, returns true
   when any existed, and returns false for an id the store does not hold.
7. No upsert holds more than 1,000 documents.
8. With no chunk at or above `min_score`, the answer is `no_passage_above_threshold`
   and the model gets no answer call. A score equal to `min_score` clears it. With no
   `min_score`, every chunk retrieved reaches the answer call, and the answer is
   `no_passage_above_threshold` only when the search returned no chunk.
9. The answer call holds only the chunks that cleared the threshold and the standalone
   question, and no text of the history.
10. A reply that holds `NOT_IN_PASSAGES` gives `answer_not_in_passages`.
11. Every citation points at a passage that was shown. A number outside 1 to n is
    removed from the text. A reply with no valid number gives `no_valid_citation`.
12. An answer that was given has text, at least one citation and no abstention. An
    abstention has no text and no citations.
13. With an empty history the model gets no rewrite call and the standalone question
    is the question. With a history the search uses the rewriter's output. An empty
    rewrite falls back to the question.
14. On the in-memory store, from start to end: a question is answered with a citation
    of the first version; after the document is replaced the same question cites the
    second version's text only; after the document is deleted it abstains.
15. A reply that is not a success, a timeout or a body of another shape from either
    service raises `RetrievalServiceError` or `GatewayError`, and no answer is
    returned.
16. The request to the gateway holds `model`, `messages` and `temperature` and no
    other field, and its messages have text contents.
17. The store's requests use the paths and bodies of the retrieval service, and a
    search sends the store's search mode, `k`, `include_metadata` as true and no
    filter. The store built from the settings searches in their mode.
18. `load_settings` fails and names the variable when a required one is missing, when
    `RAG_MIN_SCORE` is not a number, when `RAG_SEARCH_MODE` is not one of the three
    modes, when `RAG_MIN_SCORE` is given with a mode other than `vector`, or when
    `RAG_TOP_K` is outside 1 to 100. `RAG_MIN_SCORE` left out means no threshold.
19. The scores equal values worked by hand on made-up results. Changing only the
    answers' texts leaves the retrieval scores unchanged. An abstention on an
    answerable case counts against `answer_correct`.
20. The retrieval scores use every chunk retrieved, including those below the
    threshold and those of a case that abstained.
21. `score_answers` with another scorer gives that scorer's result for
    `answer_correct` and leaves the other scores unchanged.
22. `quotes_not_in_documents` names each case with a quote that is not in its
    document.
23. `load_documents` gives ids from front matter, else as paths inside the folder
    without the ending, leaves front matter and HTML comments out of the text, refuses
    two files with one id, and skips files of other kinds.
24. No module of the package holds a word of the example, such as "handbook",
    "employee" or "vacation".
25. No test opens a connection.
26. Each chunk of a section starts with its heading path, and its metadata holds the
    section's title, and its number when the heading starts with one.
27. A section longer than the chunk size is split, every part starts with its heading
    path, and every chunk is at most `max_characters` long.
28. A text without headings gives the chunks of `split_into_chunks` with no metadata,
    and a `#` line inside a code block is not a heading, also when the block shows a
    shorter fence.
29. One long file, many files with headings and plain files are indexed by the same
    reader and chunker, each chunk under its document's id.
30. `read_figures` reads a number with its commas, signs and units left out, gives two
    ways to write one number equal values, and does not read a citation marker, a
    number with two or more dots, a list number or a number written in words.
31. `unsupported_figures` names a figure, with its sentence, when no passage that the
    sentence cites holds it. A sentence with two markers may take a figure from either
    passage. A marker after the full stop, or alone on the next line, belongs to the
    sentence before it, and one after a blank line or before text does not. A full
    stop of `a.m.` ends a sentence only before a marker, a capital letter or the end.
32. A sentence with no marker is checked against every passage the answer cites.
33. A figure of one of the questions is supported in every sentence.
34. `figures_supported` is the share of the cases with an answer in which the figure
    check names no figure. An answer to a case the documents cannot answer counts, the
    report names each such figure with its case and what the scorer said of the answer,
    and a figure of the standalone question is supported. `format_report` asks the
    scorer once for each answer.
