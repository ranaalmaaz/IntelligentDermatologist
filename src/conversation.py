from google.genai import types
from src.gemini_client import get_client
from src.config import MODEL_NAME
from src.prompts.system_prompt import SYSTEM_PROMPT
from src.knowledge.retrieval import retrieve
from src.tools.declarations import TOOLS
from src.tools.dispatcher import execute_function_call

# def create_chat_session():
#     """Returns a fresh conversation history list. No persistent client
#     object is kept alive across turns — each message is a self-contained
#     API call, avoiding stale/closed-connection issues entirely."""
#     return []


def format_context_block(results: list) -> str:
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
    relevant knowledge base context, and lets the model call tools
    (check_ingredient_conflict / get_routine_template / lookup_product) as
    many times as it needs before producing a final text reply.

    Returns:
        {
          "reply": str,               # final text reply
              "sources": list,            # Phase 2 RAG sources (empty if none)
              "tool_result": dict | None, # last valid structured tool payload,
                                           # for main.py to render distinctly
              "tool_calls": list[str],    # names of tools invoked this turn,
                                           # for main.py/debugging visibility
            }
    """
    retrieved = retrieve(user_input)
    if retrieved:
        grounded_input = (
            f"{format_context_block(retrieved)}\n\nUser question: {user_input}"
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
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.7,
        tools=[TOOLS],
    )

    tool_calls_made = []
    last_tool_result = None
    MAX_TOOL_HOPS = 3  # max tool calls per turn

    for _ in range(MAX_TOOL_HOPS):
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=call_contents,
            config=config,
        )

        function_calls = response.function_calls
        if not function_calls:
            # No tool call this hop — the model produced its final reply.
            reply = response.text
            history.append(types.Content(role="model", parts=[types.Part(text=reply)]))
            return {
                "reply": reply,
                "sources": retrieved,
                "tool_result": last_tool_result,
                "tool_calls": tool_calls_made,
            }

        # Echo the model's turn (including its function_call parts) back
        # into the running contents, then append every tool's result as the
        # next "user" turn, per the function-calling contract.
        call_contents.append(response.candidates[0].content)

        response_parts = []
        for fc in function_calls:
            tool_calls_made.append(fc.name)
            response_part = execute_function_call(fc)
            response_parts.append(response_part)
            # response_part.function_response.response is the dict the tool
            # returned; keep the latest non-error one for the UI to render.
            payload = response_part.function_response
            if payload is not None:
                payload = payload.response
            if isinstance(payload, dict) and "error" not in payload:
                last_tool_result = {"tool": fc.name, "data": payload}

        call_contents.append(types.Content(role="user", parts=response_parts))

    # Hit MAX_TOOL_HOPS without a final text reply — surface this rather
    # than silently returning nothing.
    fallback_reply = (
        "I ran into trouble finishing that — I made several tool calls without "
        "reaching a final answer. Could you rephrase or simplify your request?"
    )
    history.append(types.Content(role="model", parts=[types.Part(text=fallback_reply)]))
    return {
        "reply": fallback_reply,
        "sources": retrieved,
        "tool_result": last_tool_result,
        "tool_calls": tool_calls_made,
    }
