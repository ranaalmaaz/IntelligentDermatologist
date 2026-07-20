from google.genai import types
from src.gemini_client import get_client
from src.config import MODEL_NAME
from src.prompts.system_prompt import SYSTEM_PROMPT


# def create_chat_session():
#     """Returns a fresh conversation history list. No persistent client
#     object is kept alive across turns — each message is a self-contained
#     API call, avoiding stale/closed-connection issues entirely."""
#     return []


def send_message(history: list, user_input: str) -> str:
    """Sends the full history plus the new user message, then appends
    both the user turn and the reply to history for the next call."""
    history.append(types.Content(role="user", parts=[types.Part(text=user_input)]))

    client = get_client()
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.7,
        ),
    )

    reply = response.text
    history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
    return reply
