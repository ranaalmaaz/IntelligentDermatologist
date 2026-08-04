# SkinSense — IntelligentDermatologist

A skincare chatbot for general guidance. Not a substitute for professional dermatological advice.

**Status:** Phase 3 complete — Structured Outputs & Tool Calling

---

## What Phase 3 adds

Phase 2 gave the bot grounded *facts* — ingredient information pulled from a retrieved
knowledge base instead of the model's memory. It still could only ever *talk about* a
routine or a conflict, in prose, because nothing behind it actually computed anything.

Phase 3 adds real function calling on top of the existing RAG-grounded chat, so the model
can invoke actual code and reason over a computed result instead of just narrating from
retrieved text:

- **Three tools** — `check_ingredient_conflict(ingredients)`, `get_routine_template(skin_type,
  concerns)`, `lookup_product(name)` — each a pure Python function with zero Gemini
  dependency, independently unit-tested.
- **The model decides when to call them** — tool declarations are attached to every request,
  but nothing forces a call; a question with no tool-relevant content gets an ordinary
  grounded reply, same as Phase 2.
- **A real multi-turn tool-calling loop** — `send_message()` now loops (capped at
  `MAX_TOOL_HOPS`) so the model can call a tool, see the result, call another tool if needed
  (e.g. `lookup_product` for each named product, then `check_ingredient_conflict` on the
  combined ingredient list), and only then produce final text.
- **Schema-validated structured output** — `get_routine_template`'s result is checked against
  a pydantic `Routine` model (ordered steps, one step per category per AM/PM block, no
  sunscreen in PM) before it's ever returned; a construction bug produces a clean
  `{"error": ...}` instead of a malformed routine reaching the UI.
- **Real UI rendering** — routines render as two AM/PM columns of numbered category cards;
  conflicts render as severity-colored warning cards (🔴/🟠/🔵), not JSON dumps or plain
  prose bullets.
- **Category-stacking rules on top of the raw knowledge base** — some real conflicts (two
  retinoids, two+ exfoliating acids) aren't a single documented pairwise `interactions`
  entry in the source data; a small explicit rule table in `ingredient_conflict.py` catches
  these on top of the literal pairwise lookups.

## Architecture

```
User message
     │
     ▼
retrieve(query)  ──►  (unchanged from Phase 2 — RAG grounding for ingredient facts)
     │
     ▼
send_message() tool-calling loop:
     │
     ├──► generate_content(contents, tools=[TOOLS])
     │
     ├──► response.function_calls empty? ──yes──► return final reply + last tool_result
     │              │
     │             no
     │              ▼
     │    execute_function_call(fc)  ──►  dispatcher.REGISTRY[fc.name](**fc.args)
     │              │                              │
     │              │                    ┌─────────┴─────────┐
     │              │                    ▼                   ▼
     │              │           tool succeeds        tool raises / validation fails
     │              │                    │                   │
     │              │           real structured        {"error": "..."}
     │              │           dict returned
     │              │                    │                   │
     │              │                    └─────────┬─────────┘
     │              ▼                               ▼
     │     Part.from_function_response(name, response)
     │              │
     └──── append as next "user" turn, loop again (up to MAX_TOOL_HOPS)
                     │
                     ▼
        get_routine_template() specifically also runs its candidate
        dict through Routine.model_validate() before returning —
        a bad routine never leaves this function as if it were valid
                     │
                     ▼
main.py  ──►  render_tool_result() dispatches by tool name to
              render_routine() / render_conflicts() / render_product()
              — real Streamlit cards, not raw JSON
```

## Project structure

```
IntelligentDermatologist/
├── main.py                              # Streamlit app — chat UI, sources panel,
│                                         # tool-result cards (routine/conflict/product)
├── pyproject.toml                       # deps (+ pydantic), pytest config
│
├── data/
│   ├── ingredients/
│   │   └── ingredients_knowledge_base.json   # 100 ingredient docs (Phase 2, reused —
│   │                                         # interactions field feeds conflict checking)
│   ├── products/
│   │   └── product_database.json        # NEW — 28 real products → ingredient lists,
│   │                                     # backs lookup_product
│   └── routines/
│       └── routine_rules.json           # NEW — canonical step order, AM/PM availability,
│                                         # skin-type notes, concern → category/frequency map
│
├── src/
│   ├── config.py                        # MODEL_NAME, EMBED_MODEL_NAME, API key
│   ├── gemini_client.py                 # shared Gemini API client
│   ├── conversation.py                  # UPDATED — send_message() is now a tool-calling
│   │                                     # loop, not a single API call
│   │
│   ├── prompts/
│   │   └── system_prompt.py             # UPDATED — added TOOL USE policy section
│   │
│   ├── knowledge/                       # unchanged (Phase 2 RAG: loader/embed/retrieval)
│   │
│   ├── tools/                           # NEW — the "does things" layer
│   │   ├── __init__.py
│   │   ├── declarations.py              # Gemini FunctionDeclaration/Tool schemas
│   │   ├── dispatcher.py                # name → callable REGISTRY, executes a
│   │   │                                # model's function_call, wraps errors safely
│   │   ├── ingredient_conflict.py       # check_ingredient_conflict() — pairwise KB
│   │   │                                # interactions + category-stacking rules
│   │   ├── routine_builder.py           # get_routine_template() — builds + validates
│   │   └── product_lookup.py            # lookup_product() — exact/substring/ambiguous
│   │
│   └── schemas/                         # NEW — structured-output validation (pydantic)
│       ├── __init__.py
│       ├── routine_schema.py            # Routine / RoutineBlock / RoutineStep +
│       │                                # ordering/duplicate/sunscreen-in-PM validators
│       └── conflict_schema.py           # ConflictFlag / ConflictCheckResult
│
└── tests/
    ├── test_consistency.py              # Phase 1 conversational-flow checks
    ├── test_tools.py                    # NEW — unit tests on the 3 tools, no API calls
    ├── test_schema_validation.py        # NEW — proves the validators actually reject
    │                                     # malformed input, not just accept valid input
    ├── test_success_criteria.py         # NEW — Phase 3's actual success bar (see below)
```

## Setup

Same base setup as Phase 2 (Python 3.11+, `GEMINI_API_KEY` set as an environment variable),
plus:

1. Install dependencies — `pyproject.toml` now includes `pydantic>=2` alongside
   `google-genai`, `numpy`, `streamlit`, `pytest`.
2. No new one-time index-build step is needed for Phase 3 — `data/products/` and
   `data/routines/` are read directly at runtime, not embedded.
3. Run the app:
   ```
   streamlit run main.py
   ```

## Testing

```
pytest tests/test_tools.py -v                 # tool logic only, no API calls
pytest tests/test_schema_validation.py -v     # schema rejection checks, no API calls
pytest tests/test_success_criteria.py -v -s   # deterministic tool-only success-criteria checks

RUN_LIVE_TESTS=1 pytest tests/test_success_criteria.py -v -s   # + live end-to-end model test
```

`test_success_criteria.py` is the direct check against this phase's actual bar: *"Feed it a
messy, real product list... confirm the flagged conflicts are actually correct."*
`tests/fixtures/messy_product_list.txt` is written the way people actually post routines
(casual phrasing, a retinoid added as an afterthought two weeks after another was already in
rotation, exfoliants listed with no real schedule). The automated assertions confirm the
expected conflicts (two retinoids, exfoliant stacking, documented pairwise interactions) are
present — but as with Phase 2, the printed transcript (`-s` flag) is meant to be read and
judged, not just trusted because the exit code is green. Two tests in `test_tools.py`
(`test_safe_combination_reports_no_conflicts`, `test_concern_adds_matching_step`) were found
during development to be passing for the *wrong* reason while underlying bugs were present —
a reminder that a green suite proves an assertion was true, not that it was meaningful.

## Known limitations / next steps

- **`lookup_product`'s matching is contiguous-substring only.** A query like `"Differin Gel"`
  won't match the stored name `"Differin Adapalene Gel 0.1%"`, because "Adapalene" breaks the
  substring contiguity — the words match, but not as one unbroken phrase. Worth moving to
  token-set matching (does every query word appear somewhere in the name, in any order)
  rather than pure substring containment.
- **The model composes its own tool-call arguments — it isn't a mechanical passthrough.**
  Live runs of `check_ingredient_conflict` have shown the model summarizing/trimming an
  ingredient list itself (e.g. dropping minor pH-adjusting acids from a longer product
  formula) rather than passing through everything a prior `lookup_product` call returned
  verbatim. Not necessarily wrong, but real: two runs of the same message can check a
  slightly different ingredient set.
- **A tool succeeding doesn't guarantee the final reply mentions it.** One live run correctly
  flagged 12 real conflicts (including the two-retinoid HIGH severity case) but the model's
  own text reply only asked a clarifying question about two unrelated unresolved products,
  never summarizing the flags it already had real data on. The system prompt's TOOL USE
  section may need a rule addressing this directly: summarize what *could* be resolved even
  when some named products can't be found.
- **One category per AM/PM slot means multiple concerns mapping to the same category get
  merged into one step's notes, not sequenced as separate steps.** Three concerns all needing
  a PM serum currently produce one crowded "Serum / Treatment" card with three "Also:"
  concatenated notes, rather than distinguishing "do the retinoid most nights, the hydrating
  serum daily, alternate the soothing serum" as separate guidance. Correct given the current
  schema (`no_duplicate_categories`), but a real simplification worth flagging — extending
  `RoutineStep` to hold an ordered list of sub-items per category would model this more
  accurately if it becomes a priority.
- **Interaction data is still one-directional in the source JSON**, same limitation noted in
  Phase 2 — `_pairwise_kb_conflicts` checks both directions in code to compensate, but the
  underlying data itself hasn't been made symmetric.
- **The knowledge base's `interactions` field mixes actual cautions with descriptions of
  deliberately beneficial pairings** (e.g. niacinamide/ceramide "paired specifically to
  offset" an active's irritation) with no structural field distinguishing the two — currently
  filtered by a keyword denylist (`_BENIGN_PHRASES`) in `ingredient_conflict.py`, which is a
  heuristic, not a guarantee against future false positives if new KB entries use different
  phrasing.# SkinSense — IntelligentDermatologist

A skincare chatbot for general guidance. Not a substitute for professional dermatological advice.

**Status:** Phase 3 complete — Structured Outputs & Tool Calling

---

## What Phase 3 adds

Phase 2 gave the bot grounded *facts* — ingredient information pulled from a retrieved
knowledge base instead of the model's memory. It still could only ever *talk about* a
routine or a conflict, in prose, because nothing behind it actually computed anything.

Phase 3 adds real function calling on top of the existing RAG-grounded chat, so the model
can invoke actual code and reason over a computed result instead of just narrating from
retrieved text:

- **Three tools** — `check_ingredient_conflict(ingredients)`, `get_routine_template(skin_type,
  concerns)`, `lookup_product(name)` — each a pure Python function with zero Gemini
  dependency, independently unit-tested.
- **The model decides when to call them** — tool declarations are attached to every request,
  but nothing forces a call; a question with no tool-relevant content gets an ordinary
  grounded reply, same as Phase 2.
- **A real multi-turn tool-calling loop** — `send_message()` now loops (capped at
  `MAX_TOOL_HOPS`) so the model can call a tool, see the result, call another tool if needed
  (e.g. `lookup_product` for each named product, then `check_ingredient_conflict` on the
  combined ingredient list), and only then produce final text.
- **Schema-validated structured output** — `get_routine_template`'s result is checked against
  a pydantic `Routine` model (ordered steps, one step per category per AM/PM block, no
  sunscreen in PM) before it's ever returned; a construction bug produces a clean
  `{"error": ...}` instead of a malformed routine reaching the UI.
- **Real UI rendering** — routines render as two AM/PM columns of numbered category cards;
  conflicts render as severity-colored warning cards (🔴/🟠/🔵), not JSON dumps or plain
  prose bullets.
- **Category-stacking rules on top of the raw knowledge base** — some real conflicts (two
  retinoids, two+ exfoliating acids) aren't a single documented pairwise `interactions`
  entry in the source data; a small explicit rule table in `ingredient_conflict.py` catches
  these on top of the literal pairwise lookups.

## Architecture

```
User message
     │
     ▼
retrieve(query)  ──►  (unchanged from Phase 2 — RAG grounding for ingredient facts)
     │
     ▼
send_message() tool-calling loop:
     │
     ├──► generate_content(contents, tools=[TOOLS])
     │
     ├──► response.function_calls empty? ──yes──► return final reply + last tool_result
     │              │
     │             no
     │              ▼
     │    execute_function_call(fc)  ──►  dispatcher.REGISTRY[fc.name](**fc.args)
     │              │                              │
     │              │                    ┌─────────┴─────────┐
     │              │                    ▼                   ▼
     │              │           tool succeeds        tool raises / validation fails
     │              │                    │                   │
     │              │           real structured        {"error": "..."}
     │              │           dict returned
     │              │                    │                   │
     │              │                    └─────────┬─────────┘
     │              ▼                               ▼
     │     Part.from_function_response(name, response)
     │              │
     └──── append as next "user" turn, loop again (up to MAX_TOOL_HOPS)
                     │
                     ▼
        get_routine_template() specifically also runs its candidate
        dict through Routine.model_validate() before returning —
        a bad routine never leaves this function as if it were valid
                     │
                     ▼
main.py  ──►  render_tool_result() dispatches by tool name to
              render_routine() / render_conflicts() / render_product()
              — real Streamlit cards, not raw JSON
```

## Project structure

```
IntelligentDermatologist/
├── main.py                              # Streamlit app — chat UI, sources panel,
│                                         # tool-result cards (routine/conflict/product)
├── pyproject.toml                       # deps (+ pydantic), pytest config
│
├── data/
│   ├── ingredients/
│   │   └── ingredients_knowledge_base.json   # 100 ingredient docs (Phase 2, reused —
│   │                                         # interactions field feeds conflict checking)
│   ├── products/
│   │   └── product_database.json        # NEW — 28 real products → ingredient lists,
│   │                                     # backs lookup_product
│   └── routines/
│       └── routine_rules.json           # NEW — canonical step order, AM/PM availability,
│                                         # skin-type notes, concern → category/frequency map
│
├── src/
│   ├── config.py                        # MODEL_NAME, EMBED_MODEL_NAME, API key
│   ├── gemini_client.py                 # shared Gemini API client
│   ├── conversation.py                  # UPDATED — send_message() is now a tool-calling
│   │                                     # loop, not a single API call
│   │
│   ├── prompts/
│   │   └── system_prompt.py             # UPDATED — added TOOL USE policy section
│   │
│   ├── knowledge/                       # unchanged (Phase 2 RAG: loader/embed/retrieval)
│   │
│   ├── tools/                           # NEW — the "does things" layer
│   │   ├── __init__.py
│   │   ├── declarations.py              # Gemini FunctionDeclaration/Tool schemas
│   │   ├── dispatcher.py                # name → callable REGISTRY, executes a
│   │   │                                # model's function_call, wraps errors safely
│   │   ├── ingredient_conflict.py       # check_ingredient_conflict() — pairwise KB
│   │   │                                # interactions + category-stacking rules
│   │   ├── routine_builder.py           # get_routine_template() — builds + validates
│   │   └── product_lookup.py            # lookup_product() — exact/substring/ambiguous
│   │
│   └── schemas/                         # NEW — structured-output validation (pydantic)
│       ├── __init__.py
│       ├── routine_schema.py            # Routine / RoutineBlock / RoutineStep +
│       │                                # ordering/duplicate/sunscreen-in-PM validators
│       └── conflict_schema.py           # ConflictFlag / ConflictCheckResult
│
└── tests/
    ├── test_consistency.py              # Phase 1 conversational-flow checks
    ├── test_tools.py                    # NEW — unit tests on the 3 tools, no API calls
    ├── test_schema_validation.py        # NEW — proves the validators actually reject
    │                                     # malformed input, not just accept valid input
    ├── test_success_criteria.py         # NEW — Phase 3's actual success bar (see below)
    └── fixtures/
        └── messy_product_list.txt       # NEW — realistic, unstructured product list
                                          # used by the success-criteria test
```

## Setup

Same base setup as Phase 2 (Python 3.11+, `GEMINI_API_KEY` set as an environment variable),
plus:

1. Install dependencies — `pyproject.toml` now includes `pydantic>=2` alongside
   `google-genai`, `numpy`, `streamlit`, `pytest`.
2. No new one-time index-build step is needed for Phase 3 — `data/products/` and
   `data/routines/` are read directly at runtime, not embedded.
3. Run the app:
   ```
   streamlit run main.py
   ```

## Testing

```
pytest tests/test_tools.py -v                 # tool logic only, no API calls
pytest tests/test_schema_validation.py -v     # schema rejection checks, no API calls
pytest tests/test_success_criteria.py -v -s   # deterministic tool-only success-criteria checks

RUN_LIVE_TESTS=1 pytest tests/test_success_criteria.py -v -s   # + live end-to-end model test
```

`test_success_criteria.py` is the direct check against this phase's actual bar: *"Feed it a
messy, real product list... confirm the flagged conflicts are actually correct."*
`tests/fixtures/messy_product_list.txt` is written the way people actually post routines
(casual phrasing, a retinoid added as an afterthought two weeks after another was already in
rotation, exfoliants listed with no real schedule). The automated assertions confirm the
expected conflicts (two retinoids, exfoliant stacking, documented pairwise interactions) are
present — but as with Phase 2, the printed transcript (`-s` flag) is meant to be read and
judged, not just trusted because the exit code is green. Two tests in `test_tools.py`
(`test_safe_combination_reports_no_conflicts`, `test_concern_adds_matching_step`) were found
during development to be passing for the *wrong* reason while underlying bugs were present —
a reminder that a green suite proves an assertion was true, not that it was meaningful.

## Known limitations / next steps

- **`lookup_product`'s matching is contiguous-substring only.** A query like `"Differin Gel"`
  won't match the stored name `"Differin Adapalene Gel 0.1%"`, because "Adapalene" breaks the
  substring contiguity — the words match, but not as one unbroken phrase. Worth moving to
  token-set matching (does every query word appear somewhere in the name, in any order)
  rather than pure substring containment.
- **The model composes its own tool-call arguments — it isn't a mechanical passthrough.**
  Live runs of `check_ingredient_conflict` have shown the model summarizing/trimming an
  ingredient list itself (e.g. dropping minor pH-adjusting acids from a longer product
  formula) rather than passing through everything a prior `lookup_product` call returned
  verbatim. Not necessarily wrong, but real: two runs of the same message can check a
  slightly different ingredient set.
- **A tool succeeding doesn't guarantee the final reply mentions it.** One live run correctly
  flagged 12 real conflicts (including the two-retinoid HIGH severity case) but the model's
  own text reply only asked a clarifying question about two unrelated unresolved products,
  never summarizing the flags it already had real data on. The system prompt's TOOL USE
  section may need a rule addressing this directly: summarize what *could* be resolved even
  when some named products can't be found.
- **One category per AM/PM slot means multiple concerns mapping to the same category get
  merged into one step's notes, not sequenced as separate steps.** Three concerns all needing
  a PM serum currently produce one crowded "Serum / Treatment" card with three "Also:"
  concatenated notes, rather than distinguishing "do the retinoid most nights, the hydrating
  serum daily, alternate the soothing serum" as separate guidance. Correct given the current
  schema (`no_duplicate_categories`), but a real simplification worth flagging — extending
  `RoutineStep` to hold an ordered list of sub-items per category would model this more
  accurately if it becomes a priority.
- **Interaction data is still one-directional in the source JSON**, same limitation noted in
  Phase 2 — `_pairwise_kb_conflicts` checks both directions in code to compensate, but the
  underlying data itself hasn't been made symmetric.
- **The knowledge base's `interactions` field mixes actual cautions with descriptions of
  deliberately beneficial pairings** (e.g. niacinamide/ceramide "paired specifically to
  offset" an active's irritation) with no structural field distinguishing the two — currently
  filtered by a keyword denylist (`_BENIGN_PHRASES`) in `ingredient_conflict.py`, which is a
  heuristic, not a guarantee against future false positives if new KB entries use different
  phrasing.