# Decisions

A dated log of decisions about this repo: what was chosen, and what was turned down or not
built.

## Keeping this log

- Add an entry when the user decides for or against something that someone might later
  question or redo, for example a feature that was considered and not built. Leave out
  routine implementation detail.
- Add new entries at the end. Don't edit old entries. To reverse a decision, add a new
  entry that names the one it replaces.
- Before proposing a new approach or feature, search this file for an earlier decision on
  it.
- When this file gets long, move the older entries to `docs/decisions/` and link to them
  from here.

## Entry format

```markdown
### YYYY-MM-DD: the decision in one sentence

- Why: the reason, in a sentence or two.
- Rejected or not built: what was turned down, and why.
```

## Log

### 2026-12-05: the main idea is grounded question answering

- Why: the owner chose it. Retrieval, generation and abstention are the parts, and the
  capability they serve is that an answer comes from the documents, cites its passages
  and is declined when the passages do not hold it.
- Rejected or not built: "retrieval, generation and abstention" as the statement of the
  main idea.

### 2026-12-05: the first version is multi-turn, with a rewrite of the follow-up

- Why: the owner chose it. A person asks follow-up questions, and "And after five
  years?" searched as written finds nothing useful. The caller sends the earlier turns,
  and one model call rewrites the follow-up before the search.
- Rejected or not built: a single-turn first version with a named place for the
  rewrite, which every draft spec proposed. Also a store of conversations in the
  pipeline: the caller keeps them.

### 2026-12-05: the example is a made-up company's employee handbook of about 50 pages

- Why: the owner chose it. It is written once with a language model and kept in the
  repo, and its facts can be set so that a cited answer, a follow-up, an abstention and
  a replaced document all show.
- Rejected or not built: a public data set of multi-turn questions over documents, and
  a slice of a public handbook with questions written for it.

### 2026-12-05: the pipeline is plain functions, with Chonkie for chunking and the OpenAI SDK for the gateway

- Why: the owner chose it. The pipeline is what the template teaches, and a framework
  would hide its steps behind the framework's own classes. Where a small library does
  one piece, the library is used.
- Rejected or not built: LangChain, which the owner called bloated. LlamaIndex and
  Haystack, which would each need an adapter for the two services and would then only
  run five steps in order. `langchain-text-splitters`, which installs
  `langchain-core`. A chunker and an HTTP client for the gateway written by hand, which
  every draft spec had.

### 2026-12-05: the evaluation scores an answer by required text, behind a scorer that can be swapped

- Why: the owner chose it. The check needs no package, gives the same result on every
  run and runs in CI. The scorer is one interface, so whatever says an answer is
  correct can replace it.
- Rejected or not built: an entailment model, because it installs PyTorch. A model as
  judge through the gateway, which costs a call per question and varies between runs.
  Ragas, which the owner called bloated.

### 2026-12-05: the pipeline calls the retrieval service and the LLM gateway, and holds no search or provider code

- Why: where a production team uses an existing service, the template uses it too.
  Both services exist as templates. Left to the agent.
- Rejected or not built: a small vector table of the pipeline's own, with the
  retrieval service as a swap, which one draft spec had.

### 2026-12-05: the search is in vector mode, and the threshold has no default

- Why: the retrieval service's hybrid score is a sum of 1 / (60 + rank), so the first
  result scores about the same whatever its relevance, and a threshold on it stops
  nothing. A vector score is 1 minus the cosine distance. The threshold depends on the
  embedding model, so it is set from the scores the evaluation prints. Left to the
  agent.
- Rejected or not built: hybrid search as the default, which two draft specs had, and
  a fixed threshold of 0.35, which one had.

### 2026-12-05: the chunks of an earlier version are removed by deleting a fixed range of ids

- Why: the retrieval service deletes by a list of ids and not by a filter. Chunk ids
  are the document's id and a position, so the ids an earlier version may have used are
  known without a record of them, up to a cap of 1,000 chunks per document. The upsert
  comes first, so a failure leaves the earlier version whole. Left to the agent.
- Rejected or not built: a local record of chunk ids per document, which is a second
  store that can differ from the service. Finding the chunks by a filtered search and
  then deleting them before the upsert, which loses the document when the upsert fails.

### 2026-12-05: the model writes the answer, with numbered citations and three places to abstain

- Why: an answer may need two passages, which an answer made of quotes cannot give. A
  threshold alone passes a passage that is on the topic and lacks the fact, so the
  model may decline. An answer that cites no passage shown cannot be said to come from
  the documents, so it is withheld. The gateway refuses a request for JSON output, so
  the citations are `[n]` in the text. Left to the agent.
- Rejected or not built: an answer of exact quotes only, which one draft spec had. A
  check that each cited passage supports its claim, which no draft spec built.

### 2026-12-05: the earlier turns go to the rewrite only

- Why: with the turns in the answer call, an earlier answer could act as a source
  beside the passages. Left to the agent.
- Rejected or not built: the conversation in the answer call.

### 2026-12-06: the handbook is one file, indexed as one document per chapter

- Why: the owner chose one long handbook with numbered sections, since a knowledge base
  often comes as one large file. How such a file is cut depends on the source, so the
  cut into chapters is in the example's own script, and the pipeline indexes whatever
  files it is given. Answers cite a section number, not a page, which moves with the
  layout. Replacing a document is shown by the tests, not by a revised copy. This
  replaces the 2026-12-05 entry's replaced document in the example.
- Rejected or not built: 12 to 16 handbook files, a revised leave document, and a cut
  into chapters inside the pipeline.

### 2026-12-06: a search turns the retrieval service's guards off

- Why: the run against the real services showed the number guard removing the passage
  that answers a question holding a number. "Are the 48 sick hours included in my 19
  vacation days?" got no passage, because the passage that answers it holds other
  numbers. The guards suit a product search, where a 16 inch monitor is a wrong result
  for "15 inch monitor".
- Rejected or not built: the service's defaults, which the spec first kept.

### 2026-12-06: Add the community files from agent-repo-template 2026-12-06.1

- Why: the repo is public, and GitHub's Community standards checklist looks for a code of
  conduct, a contributing guide, a security policy, issue templates and a pull request
  template. All five were added; security reports go through GitHub's private
  vulnerability reporting.
- Rejected or not built: an email or forwarding address for reports, since the maintainer
  is one person; the Contributor Covenant, whose promise to investigate every report one
  person cannot keep.

### 2026-12-15: an answer's figures are checked against its cited passages, in the pipeline

- Why: a valid citation does not show that the passage supports the claim. A check that
  each number of a sentence is in a passage the sentence cites needs no model call. It
  takes the answer, its sentences and its markers, which only the pipeline holds. It is a
  score of the evaluation first, and a way to abstain only if the evaluation shows that
  it rarely marks a right answer.
- Rejected or not built: the check inside the retrieval service, which never sees an
  answer and whose number guard compares a query with a document; a call to that service
  for reading numbers, which adds a request to the answer path for a function that needs
  no service; a package shared by the two repos, with two users so far; unit conversion
  and a tolerance, since the model writes the answer from the passage; figures worked out
  from the passages, which need formulas written by hand per document.

### 2026-12-15: the example handbook and its cases are under CC BY 4.0

- Why: the handbook and the evaluation's cases are text and data, and the MIT license is
  written for software. CC BY 4.0 lets anyone use them and says how to credit them. The
  code, with the script that cuts the handbook into chapters, stays under MIT.
- Rejected or not built: MIT for the whole repo, as before; a license that forbids
  commercial use or changes.

### 2026-12-15: the figure check stays a score of the evaluation and is not a way to abstain

- Why: the example's evaluation was run once against the two real services, 36 cases
  with a small model. The check named a figure in one of the 28 answers, and that answer
  was right: it worked 91.2 hours out as 152 × 24 ÷ 40, and the passage holds 152, 24
  and 40 but not 91.2. The scorer refused two answers, and neither held a wrong figure.
  At answer time the check would have refused one right answer and stopped no wrong one.
  In the evaluation's report a person reads the named figure and judges it.
- Rejected or not built: a setting, off when not given, that abstains with a fourth
  reason when a figure is not in a cited passage; reading a figure worked out from the
  passage's figures as supported, which needs the sums a model may do written by hand.

### 2026-12-17: a replace deletes the document's chunks by a filter and then upserts the new ones

- Why: the retrieval service now deletes by a metadata filter, and each chunk's
  metadata holds its document's id. With the upsert first, a search between the two
  requests, or after a delete that failed, found the new chunks together with what was
  left of the earlier version. With the delete first, a search never finds chunks of
  two versions together. Between the two requests the document is missing, and if the
  upsert fails it stays missing until the document is indexed again.
  `ChunkStore.delete` takes a document's id in place of a list of chunk ids. This
  replaces the 2026-12-05 entry "the chunks of an earlier version are removed by
  deleting a fixed range of ids", and with it the rule that the upsert comes first.
- Rejected or not built: keeping the upsert first with a delete of a fixed range of
  ids, which leaves two versions together between the requests.

### 2026-12-17: the score threshold is optional and the search mode is a setting

- Why: search by words matters for names, codes and clause numbers, and the pipeline
  searched in vector mode only, because it abstains at a score threshold and a hybrid
  score cannot take one. Without a threshold the pipeline still abstains when the
  model finds no answer in the passages. `RAG_SEARCH_MODE` gives `vector`, `bm25` or
  `hybrid`, and `RAG_MIN_SCORE` may be left out. The default stays vector mode, and the
  handbook example keeps its threshold. This replaces the 2026-12-05 entry "the search
  is in vector mode, and the threshold has no default".
- Rejected or not built: a threshold with `bm25` or `hybrid`, which is refused when the
  settings are read, because a threshold on those scores stops nothing.
