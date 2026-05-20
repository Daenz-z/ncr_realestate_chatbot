# utils/session.py
# PURPOSE: Manages the chat conversation history.
#
# WHY THIS IS NEEDED:
# Streamlit reruns the ENTIRE script every time something happens
# (every button click, every message sent). Without this, the chat
# history would disappear on every rerun.
#
# st.session_state is Streamlit's built-in "memory" — it keeps
# data alive between reruns within the same browser session.

import streamlit as st

# The maximum number of back-and-forth exchanges to remember.
# 1 turn = 1 user message + 1 assistant response = 2 messages.
# We limit this so the app doesn't send too many tokens to the API.
MAX_TURNS = 10


def init_session():
    """
    Sets up the session state when the app first loads.
    Think of this as opening a new notebook before taking notes.
    
    If the session already has data (user hasn't refreshed the page),
    this function does nothing — it doesn't overwrite existing data.
    """
    # 'messages' stores all chat messages (user + assistant)
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # 'preferences' stores the current sidebar filter settings
    if "preferences" not in st.session_state:
        st.session_state.preferences = {}


def get_history() -> list:
    """
    Returns all chat messages as a list.
    
    Each message is a dict like:
      {"role": "user",      "content": "What's the rent in BGC?"}
      {"role": "assistant", "content": "BGC 2BR condos rent for..."}
    
    This list is passed to Claude Haiku so it can follow the conversation.
    """
    return st.session_state.get("messages", [])


def append_message(role: str, content: str):
    """
    Adds a new message to the conversation history.
    
    Parameters:
    - role: either "user" (the person chatting) or "assistant" (Claude Haiku)
    - content: the text of the message
    
    After adding, it trims the history to stay within MAX_TURNS.
    """
    if "messages" not in st.session_state:
        st.session_state.messages = []

    st.session_state.messages.append({
        "role": role,
        "content": content
    })

    # Keep the conversation manageable in length
    _trim_history()


def _trim_history():
    """
    Removes the OLDEST messages if the conversation gets too long.
    
    WHY: Sending very long conversation history to the API
    increases both cost and response time. We keep only the
    most recent MAX_TURNS exchanges.
    """
    # Each "turn" has 2 messages: one from user, one from assistant
    max_messages = MAX_TURNS * 2

    if len(st.session_state.messages) > max_messages:
        # Slice the list to keep only the most recent messages
        # The [-max_messages:] means "take the last N items"
        st.session_state.messages = st.session_state.messages[-max_messages:]


def clear_history():
    """
    Clears the entire conversation history and starts fresh.
    Called when the user clicks the "Clear chat" button.
    """
    st.session_state.messages = []
