import streamlit as st
from src.conversation import send_message
import traceback

st.set_page_config(page_title="SkinSense", page_icon=":face_with_thermometer:")

st.title("SkinSense")
st.caption(
    "A skincare chatbot for general guidance. Not a substitute for professional "
    "dermatological advice."
)

if "gemini_history" not in st.session_state:
    st.session_state.gemini_history = []


if "chat_history" not in st.session_state:
    st.session_state.chat_history = []  # list of {"role":..., "content":...}

CATEGORY_LABELS = {
    "cleanser": "Cleanser",
    "toner": "Toner",
    "exfoliant": "Exfoliant",
    "serum": "Serum / Treatment",
    "moisturizer": "Moisturizer",
    "sunscreen": "Sunscreen",
}

SEVERITY_RENDER = {
    "high": ("error", "🔴"),
    "moderate": ("warning", "🟠"),
    "low": ("info", "🔵"),
}


def render_sources(sources):
    if not sources:
        return
    with st.expander(f"Sources ({len(sources)})"):
        for s in sources:
            st.markdown(
                f"**{s['ingredient_name']}** — {s['chunk_type']} "
                f"(similarity: {s['score']})"
            )
            st.caption(s["text"])


def render_tool_result(tool_result):
    """Renders a structured tool payload (routine or conflict check) as real
    UI instead of a raw JSON dump."""
    if not tool_result:
        return

    tool_name = tool_result.get("tool")
    data = tool_result.get("data", {})

    if tool_name == "get_routine_template":
        render_routine(data)
    elif tool_name == "check_ingredient_conflict":
        render_conflicts(data)
    elif tool_name == "lookup_product":
        render_product(data)


def render_routine(routine: dict):
    st.markdown(f"**Routine — {routine.get('skin_type', '').title()} skin**")
    if routine.get("skin_type_note"):
        st.caption(routine["skin_type_note"])

    col_am, col_pm = st.columns(2)
    for col, label, steps in (
        (col_am, "AM", routine.get("am", [])),
        (col_pm, "PM", routine.get("pm", [])),
    ):
        with col:
            st.markdown(f"**{label}**")
            for step in sorted(steps, key=lambda s: s["order"]):
                category_label = CATEGORY_LABELS.get(
                    step["category"], step["category"].title()
                )
                st.markdown(f"{step['order']}. **{category_label}**")
                if step.get("note"):
                    st.caption(step["note"])


def render_conflicts(result: dict):
    conflicts = result.get("conflicts", [])
    unresolved = result.get("unresolved_ingredients", [])

    if result.get("safe"):
        st.success("No conflicts found among the ingredients checked.")
    else:
        for c in conflicts:
            level, icon = SEVERITY_RENDER.get(c["severity"], ("info", "⚪"))
            message = f"{icon} **{' + '.join(c['ingredients'])}** — {c['reason']}"
            getattr(st, level)(message)

    if unresolved:
        st.caption(
            "Not found in the knowledge base (skipped): " + ", ".join(unresolved)
        )


def render_product(product: dict):
    if not product.get("found"):
        if product.get("ambiguous_matches"):
            st.info(
                f"Multiple products matched '{product['query']}': "
                + ", ".join(product["ambiguous_matches"])
            )
        else:
            st.info(f"'{product.get('query')}' wasn't found in the product database.")
        return
    st.markdown(
        f"**{product['name']}** ({product['brand']}) — {product['category'].title()}"
    )
    st.caption("Ingredients: " + ", ".join(product["ingredients"]))


# Show existing chats
for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        render_sources(message.get("sources", []))
        render_tool_result(message.get("tool_result"))


# Handle new input/message
user_input = st.chat_input("Describe your skin (type, concerns, sensitivities)...")

if user_input:
    # save and display the new message
    st.session_state.chat_history.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Get the bot's response and display it
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            sources = []
            tool_result = None

            try:
                reply = send_message(st.session_state.gemini_history, user_input)
                output = reply["reply"]
                sources = reply["sources"]
                tool_result = reply["tool_result"]
            except Exception as e:
                # Log full details to the console/Replit logs — this is what
                # actually tells you what's going wrong, not the user-facing message
                print(f"--- ERROR: {type(e).__name__} ---")
                print(f"Message: {e}")
                print(traceback.format_exc())
                print("--- END ERROR ---")

                error_type = type(e).__name__
                error_msg = str(e).lower()

                if "closed" in error_msg:
                    # Stale client/session — self-heal by recreating it
                    st.session_state.gemini_histroy = []
                    output = (
                        "That connection had gone stale — I've reset it. "
                        "Please send your message again."
                    )
                elif "429" in error_msg or "rate" in error_msg or "quota" in error_msg:
                    output = (
                        "Looks like the free tier rate limit was actually hit this time. "
                        "Wait a minute before trying again."
                    )
                elif "timeout" in error_msg or "timed out" in error_msg:
                    output = "The request timed out — try again, the network may be slow right now."
                elif (
                    "401" in error_msg
                    or "403" in error_msg
                    or "api key" in error_msg
                    or "unauthorized" in error_msg
                ):
                    output = "Authentication issue — double check GEMINI_API_KEY in Replit Secrets."
                else:
                    output = (
                        f"Something went wrong ({error_type}). "
                        "Check the console/logs for details."
                    )
        # Display the bot's reply
        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": output,
                "sources": sources,
                "tool_result": tool_result,
            }
        )
        st.markdown(output)
        render_sources(sources)
        render_tool_result(tool_result)


# Sidebar
with st.sidebar:
    st.subheader("About")
    st.write(
        "This prototype gives general skincare suggestions and always recommends "
        "seeing a dermatologist for persistent or severe issues. Ingredient facts "
        "are grounded in a retrieved knowledge base (shown as Sources), and the "
        "bot can call real tools to check ingredient conflicts, build a structured "
        "routine, or look up a named product — shown as cards/warnings above, not "
        "raw JSON."
    )
    if st.button("Reset conversation"):
        st.session_state.chat_history = []
        st.session_state.gemini_history = []
        st.rerun()
