# SkinSense — IntelligentDermatologist

A skincare chatbot for general guidance. Not a substitute for professional dermatological advice.

**Status:** Phase 2 complete — Grounded Knowledge (RAG)

---

## What Phase 2 adds

Phase 1 was a Streamlit chatbot backed directly by Gemini — helpful, but it could confidently
state ingredient facts (benefits, contraindications, interactions) that were plausible-sounding
guesses rather than verified information.

Phase 2 adds a retrieval-augmented generation (RAG) layer on top of the existing chat, so
ingredient facts come from a curated knowledge base instead of the model's memory:

- **Knowledge base** — 100 ingredient documents (retinol, niacinamide, salicylic acid,
  hyaluronic acid, and 96 others), each with benefits, contraindications, interactions, and
  usage notes.
- **Chunking per ingredient** — each ingredient produces a "profile" chunk and, if it has
  documented interactions, a separate "interactions" chunk — not arbitrary character splits.
- **Local embedding index** — every chunk is embedded once and stored as a NumPy array plus a
  parallel JSON metadata file. No vector database; a local `.npy`/`.json` pair is enough at
  this scale.
- **Retrieval before generation** — every user message is embedded and compared against the
  index before the chat model responds. Retrieved chunks are injected into that single API call
  as grounding context; the model is instructed to use them and cite which ingredient they came
  from.
- **Relevance filter** — if nothing clears a similarity threshold, no context is injected, and
  the model is told explicitly to say it doesn't have reliable information, rather than guess.
- **Visible sources** — the Streamlit UI shows a "Sources" expander under any reply that used
  retrieved context, listing the ingredient, chunk type, and similarity score.

## Architecture

```
User question
     │
     ▼
retrieve(query)  ──► embed query ──► cosine similarity vs. stored chunk embeddings
     │                                          │
     │                              top-k above threshold?
     │                            ┌─────yes─────┴─────no──────┐
     │                            ▼                            ▼
     │                  return matching chunks          return [] (empty)
     ▼
send_message()  ──► inject chunks as context (or "nothing found" flag)
     │               into this call only — not stored in permanent history
     ▼
Gemini chat model ──► grounded reply, citing sources when context was used
     │
     ▼
Streamlit UI  ──► renders reply + "Sources" expander (if any)
```

## Project structure

```
IntelligentDermatologist/
├── main.py                              # Streamlit app (chat UI + sources panel)
├── pyproject.toml                       # deps + pytest config (pythonpath fix for src/ imports)
│
├── data/
│   └── ingredients/
│       └── ingredients_knowledge_base.json   # 100 ingredient source documents
│
├── src/
│   ├── config.py                        # MODEL_NAME, EMBEDDING_MODEL_NAME, API key
│   ├── gemini_client.py                 # shared Gemini API client
│   ├── conversation.py                  # send_message(): retrieval + grounded generation
│   │
│   ├── prompts/
│   │   └── system_prompt.py             # conversation flow rules + grounding rule
│   │
│   └── knowledge/
│       ├── loader.py                    # JSON → per-ingredient chunks
│       ├── embed.py                     # one-time: embeds all chunks, builds the index
│       ├── retrieval.py                 # runtime: query → top-k relevant chunks
│       ├── list_embedding_models.py     # lists embedding models available to your API key
│       └── index/                       # generated — do not hand-edit
│           ├── embeddings.npy
│           └── chunks.json
│
└── tests/
    ├── test_consistency.py              # Phase 1 conversational-flow checks
```

## Setup

Requires Python 3.11+, a Replit (or similar) environment, and a `GEMINI_API_KEY` set as an
environment variable / Replit Secret.

1. Install dependencies (`google-genai`, `numpy`, `streamlit`, `pytest`).
2. Confirm which embedding model your API key has access to:
   ```
   python -m src.knowledge.list_embedding_models
   ```
   Set the result as `EMBEDDING_MODEL_NAME` in `src/config.py`.
3. Build the knowledge base index (one-time, or whenever
   `data/ingredients/ingredients_knowledge_base.json` changes):
   ```
   python -m src.knowledge.embed
   ```
   This calls the embedding API once per chunk (137 calls at current knowledge base size) and
   writes `src/knowledge/index/embeddings.npy` + `chunks.json`. It checkpoints progress, so if
   it's interrupted (quota limit, network drop), rerunning it resumes rather than starting over.
4. Run the app:
   ```
   streamlit run main.py
   ```

## Testing

```
pytest tests/test_retrieval.py -v          # local index only, no live API calls, safe to run anytime
pytest tests/test_consistency.py -v        # Phase 1 flow checks
RUN_LIVE_TESTS=1 pytest tests/test_success_criteria.py -v -s   # live API — costs quota, opt-in
```

`test_success_criteria.py` is the direct check against the Phase 2 success criteria: 10 known
ingredient-interaction questions, asserting the bot cites the correct source and that its answer
contains expected keywords. The keyword check is a heuristic, not a substitute for reading the
printed transcript (`-s` flag) and judging correctness yourself — that's the actual bar the
phase description sets.

## Known limitations / next steps

- **Interaction data is one-directional in the source JSON** — e.g. retinol's entry lists its
  interaction with vitamin C, but vitamin C's entry doesn't repeat it. Retrieval still works
  either way since it matches on ingredient names in the query, but a symmetric cross-reference
  would make the data more robust to odd phrasings.
- **Knowledge base content was drafted, not independently fact-checked against a clinical
  source** — worth reviewing before treating it as ground truth for anything beyond the eval set.

- **No vector database** — fine at 137 chunks; would need revisiting if the knowledge base grows
  substantially (hundreds of ingredients, multi-language content, etc.).