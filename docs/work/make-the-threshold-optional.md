# Make the score threshold optional and the search mode a setting

Status: planned

## What and why

The pipeline searches in vector mode only, because it abstains when no chunk clears a
score threshold and a hybrid score cannot take one. Search by words matters for names,
codes and clause numbers. Without a threshold the pipeline still abstains when the
model finds no answer in the passages.

The user agreed on 2026-12-17 that the threshold is optional and the search mode is a
setting, and that the default stays vector mode with a threshold. This replaces the
2026-12-05 entry "the search is in vector mode, and the threshold has no default" in
`docs/DECISIONS.md`.

## Spec

- A new setting gives the search mode: `vector`, `bm25` or `hybrid`, and `vector` when
  it is not given.
- `RAG_MIN_SCORE` may be left out. Every retrieved chunk is then a passage, and the
  pipeline does not abstain before the model call.
- `RAG_MIN_SCORE` given with a mode other than `vector` is refused when the settings
  are read, because a threshold on those scores stops nothing.
- The handbook example keeps vector mode and its threshold, so its steps, its
  evaluation and the README's numbers stay as they are.
- With no threshold, the evaluation's report leaves out the share of cases stopped at
  the threshold.

## Plan

- [ ] 1. `pipeline_settings.py`, `retrieval_service_store.py` and `answer_question.py`:
      the mode setting, the optional threshold and the refusal. Proof: tests that the
      store sends the mode of the settings, that a threshold with `hybrid` or `bm25`
      is refused, and that with no threshold every retrieved chunk reaches the model
      call.
- [ ] 2. `evaluate_pipeline.py`: the report with no threshold. Proof: a test of the
      report in both cases.
- [ ] 3. `docs/SPEC.md`, `docs/spec/pipeline.md` and the README say the setting, when
      the threshold applies and what an adopter gives up without it. An entry in
      `docs/DECISIONS.md` and one in `CHANGELOG.md`. Then this file is deleted with
      its row in the README's file table.

## Open questions

None.

## Notes for the next session

Nothing is built yet. Start at step 1.
