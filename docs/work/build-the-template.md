# Build the template

Status: in progress

## What and why

Build what `docs/SPEC.md`, `docs/spec/pipeline.md` and `docs/spec/example-handbook.md`
describe. Nothing exists yet beyond the documents and the architecture diagram.

## Spec

`docs/SPEC.md` and the two files in `docs/spec/`. The rule numbers below are the ones
in `docs/spec/pipeline.md`.

## Plan

Each step ends with `npm run check` passing. Each stage is one pull request, with a
review before its merge.

Stage 1

- [x] 1. Checks, hooks and CI as `docs/agents/CHECKS.md` describes, for the Python half
      only, with the agent hooks for Claude Code. Proof: `npm run check` passes on a
      placeholder module and test, and the `check` job passes on GitHub. Then delete
      `docs/agents/START.md` and "Starting a new project" from `AGENTS.md`.

Stage 2

- [x] 2. `pipeline_types.py` and `split_into_chunks.py`. Chonkie's recursive chunker is
      read in the installed package first, and its options are set from what it has.
      Proof: rule 1.
- [x] 3. `index_documents.py`, with the in-memory chunk store in `tests/`. Proof: rules
      2 to 7.

Stage 3

- [x] 4. `retrieval_service_store.py`. Proof: rules 15 and 17, with a transport that
      answers from a script in the test.
- [x] 5. `gateway_chat_model.py`. Proof: rules 15 and 16, with the OpenAI SDK given
      such a transport.

Stage 4

- [x] 6. `prompts.py` and `rewrite_question.py`. Proof: rule 13.
- [x] 7. `answer_question.py`. Proof: rules 8 to 12, 14 and 24.

Stage 5

- [x] 8. `evaluate_pipeline.py`. Proof: rules 19 to 22.
- [x] 9. `pipeline_settings.py`, `load_documents.py` and `command_line.py`. Proof:
      rules 18, 23 and 25.

Stage 6

- [x] 10a. The reader and the chunker for documents with sections:
      `load_documents.py` takes the id from front matter and leaves out front matter
      and HTML comments; `split_at_headings.py` cuts at headings, with the heading path
      at the start of each chunk and the section in its metadata; `chat` cites the
      section. Proof: rules 2, 23 and 26 to 29.
- [x] 10b. The handbook, its chapter files and the evaluation's cases, as
      `docs/spec/example-handbook.md` describes. Proof: `quotes_not_in_documents`
      names no case, and `npm run check` still passes with the secret scan.
- [x] 11. The run against the two real services, by hand. It makes paid model calls,
      so it waits on the user's word. Index the handbook, run the evaluation, set
      `RAG_MIN_SCORE` between the highest scores of the off-topic cases and those of
      the answered cases, and run the walkthrough. Proof: each step of the walkthrough
      gives what `docs/spec/example-handbook.md` says, and the evaluation's report is
      recorded in the pull request.
- [x] 12. The README: how to start the two services, how to index, ask and evaluate,
      the swap points and the files. The architecture diagram is checked against what
      was built. Proof: on a fresh clone, the README's steps alone give one cited
      answer.

## Open questions

None.

## Notes for the next session

Steps 1 to 12 are built. The first version is tagged when step 12 is merged. The run
of step 11 used `openai/gpt-6-luna` behind the gateway's route `default`, and set
`RAG_MIN_SCORE` to 0.55: the off-topic cases score at most 0.438 and the answered cases
at least 0.663. The README gives both.
The run found that the retrieval service's number guard removed the passage that
answers a question holding a number, so the pipeline turns both guards off.
