# IntelligentDermatologist
=======
# SkinSense — Phase 1: Conversational Core

A skincare chatbot prototype built with **Streamlit** and the **Gemini API**, deployed on **Replit**. This is Phase 1 of an 8-phase project — a conversational core focused on prompt engineering and raw API usage, before any RAG, tool calling, or agentic behavior is introduced in later phases.

## What this bot does

- User describes their skin (type, concerns, sensitivities)
- Bot asks **one clarifying question** if key details are missing, rather than guessing
- Once enough information is available, bot responds in a **consistent structured format**:
  - Skin type summary
  - 2–3 general suggestions
  - A disclaimer recommending a dermatologist for persistent/severe issues
- Bot **never issues a medical diagnosis** — language is deliberately hedged (e.g., "this can be associated with..." instead of "you have...")
- Severe/urgent descriptions (pain, spreading, bleeding) skip suggestions entirely and redirect to prompt medical care

## Tech stack

| Piece | Choice | Why |
|---|---|---|
| Frontend | Streamlit | Built-in chat UI components (`st.chat_message`, `st.chat_input`), fast iteration, pure Python |
| LLM | Gemini (`google-genai` SDK) | Free tier available for development |
| Hosting | Replit | Zero local setup, built-in secrets management, webview for testing |
| Conversation state | Stateless — a plain Python list resent on every call | More robust than the SDK's stateful chat object; see [Design Decisions](#design-decisions) |

## Project structure

```
skincare-bot-phase1/
├── .replit                      # Replit run config (must have `run =` at top-level, before any section)
├── requirements.txt             # streamlit, google-genai
├── README.md
│
├── main.py                      # Streamlit entry point — UI only, no API logic
│
├── src/
│   ├── config.py                  # Reads GEMINI_API_KEY, defines MODEL_NAME
│   ├── gemini_client.py           # Creates a Gemini client
│   ├── conversation.py            # create_chat_session() / send_message() — all API logic
│   └── prompts/
│       └── system_prompt.py       # Persona, few-shot examples, disclaimer + diagnosis rules
│
└── tests/
    └── test_consistency.py      # Runs the same input 5x to check tone/structure consistency
```

## Setup

**On Replit:**
1. Add `GEMINI_API_KEY` in the Secrets pane (padlock icon in the sidebar)
2. Click **Run** — Replit installs dependencies and launches via the command in `.replit`

**Locally:**
```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export GEMINI_API_KEY=your_key_here
streamlit run main.py
```


## Design decisions

**Why a stateless conversation history instead of Gemini's built-in stateful chat object?**
The SDK's `client.chats.create()` provides a convenient chat object that auto-tracks history internally, but it holds a persistent HTTP connection that can silently close and permanently break the session — this happened repeatedly when combined with Streamlit's per-interaction script reruns. The current implementation manages history manually as a plain Python list (`st.session_state.gemini_history`), rebuilding the request from scratch on every call. This trades a small amount of code simplicity for much greater reliability, since there's no long-lived connection object left around to fail.

**Why two separate history variables in session state?**
`st.session_state.gemini_history` (a list of Gemini `types.Content` objects, used only for API calls) is kept fully separate from `st.session_state.display_history` (a list of plain dicts, used only for rendering chat bubbles). These serve different consumers and were previously a source of bugs when merged into one variable.

**Why a single large system prompt file?**
Keeping the persona, rules, and few-shot examples in one dedicated file (`src/prompts/system_prompt.py`) means prompt tuning never requires touching application logic, and changes are easy to track in isolation.

## Known limitations (expected at this phase)

- No ingredient knowledge base — the model relies on its own training data for ingredient facts, which may be incomplete or wrong. **Addressed in Phase 2 (RAG).**
- No structured/validated output (plain text formatting only, no JSON schema). **Addressed in Phase 3 (Tool Calling).**
- No persistent memory across separate app sessions — conversation history lives only in `st.session_state` for the current browser session.
- Free-tier Gemini rate limits apply during heavy testing.

## What's next

Phase 2 builds a small ingredient knowledge base, adds retrieval so the bot cites real sources instead of relying on the model's own knowledge, and adds a relevance filter so the bot says "I don't have information on that" rather than guessing.
