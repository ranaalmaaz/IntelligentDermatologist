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

# Show existing chats
for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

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
            try:
                reply = send_message(st.session_state.gemini_history, user_input)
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
                    reply = (
                        "That connection had gone stale — I've reset it. "
                        "Please send your message again."
                    )
                elif "429" in error_msg or "rate" in error_msg or "quota" in error_msg:
                    reply = (
                        "Looks like the free tier rate limit was actually hit this time. "
                        "Wait a minute before trying again."
                    )
                elif "timeout" in error_msg or "timed out" in error_msg:
                    reply = "The request timed out — try again, the network may be slow right now."
                elif (
                    "401" in error_msg
                    or "403" in error_msg
                    or "api key" in error_msg
                    or "unauthorized" in error_msg
                ):
                    reply = "Authentication issue — double check GEMINI_API_KEY in Replit Secrets."
                else:
                    reply = (
                        f"Something went wrong ({error_type}). "
                        "Check the console/logs for details."
                    )
        # Display the bot's reply
        st.session_state.chat_history.append({"role": "assistant", "content": reply})
        st.markdown(reply)

# Sidebar
with st.sidebar:
    st.subheader("About")
    st.write(
        "This is a Phase 1 prototype. It gives general skincare suggestions "
        "and always recommends seeing a dermatologist for persistent or severe issues."
    )
    if st.button("Reset conversation"):
        st.session_state.chat_history = []
        st.session_state.gemini_history = []
        st.rerun()
