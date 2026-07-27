from google.genai import types
from src.gemini_client import get_client
from src.config import MODEL_NAME
from src.prompts.system_prompt import SYSTEM_PROMPT
from src.knowledge.retrieval import retrieve

# def create_chat_session():
#     """Returns a fresh conversation history list. No persistent client
#     object is kept alive across turns — each message is a self-contained
#     API call, avoiding stale/closed-connection issues entirely."""
#     return []


def _format_context_block(results: list) -> str:
    """Turns retrieved chunks into a labeled context block the model is
    instructed (via system_prompt.py) to ground its answer in and cite."""
    lines = ["Retrieved knowledge base context — use only this for ingredient facts:"]
    for r in results:
        lines.append(
            f"\n[Source: {r['ingredient_name']} — {r['chunk_type']}]\n{r['text']}"
        )
    return "\n".join(lines)


def send_message(history: list, user_input: str) -> dict:
    """Sends the full history plus the new user message, grounded with any
    relevant knowledge base context, then appends the raw user turn and the
    reply to history for the next call.

    Returns {"reply": str, "sources": list} — "sources" is the list of
    retrieved chunk dicts (empty if nothing cleared the relevance
    threshold), for main.py to render as a sources panel.
    """
    retrieved = retrieve(user_input)
    if retrieved:
        grounded_input = (
            f"{_format_context_block(retrieved)}\n\nUser question: {user_input}"
        )
    else:
        grounded_input = (
            "No relevant knowledge base context was found for this question. "
            f"Say so rather than guessing at ingredient facts.\n\nUser question: {user_input}"
        )

    # Assemble the call contents from the history plus the new user input and the grounded input
    call_contents = history + [
        types.Content(role="user", parts=[types.Part(text=grounded_input)])
    ]

    # Save only the raw user input to history, not the grounded version
    history.append(types.Content(role="user", parts=[types.Part(text=user_input)]))

    client = get_client()
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=call_contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.7,
        ),
    )

    reply = response.text
    history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
    return {"reply": reply, "sources": retrieved}
