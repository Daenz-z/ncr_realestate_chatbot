# app.py
# PURPOSE: The main file that runs the entire chatbot application.
#          This is the "conductor" — it calls all 5 steps in the right order.
#
# ── HOW TO RUN THIS APP ──────────────────────────────────────────────────────
# 1. Make sure all packages are installed:
#       pip install -r requirements.txt
#
# 2. Copy .env.example to .env and fill in your API keys
#
# 3. In the VS Code terminal, run:
#       streamlit run app.py
#
# 4. Your browser will open at: http://localhost:8501
# ─────────────────────────────────────────────────────────────────────────────
#
# ── PIPELINE OVERVIEW ────────────────────────────────────────────────────────
# Step 1: Streamlit sidebar + sanitize user input
# Step 2: Claude Haiku understands the question → generates search keywords
# Step 3: SearchAPI fetches live Google results (no AI here)
# Step 4: Claude Haiku reads results + formats the best answer
# Step 5: Streamlit displays the answer (map / cards / TMC / chart / text)
# ─────────────────────────────────────────────────────────────────────────────
#
# WHO OWNS THIS FILE: Member 4 (Integration)

import streamlit as st
from dotenv import load_dotenv

# Import all step functions
from steps.step1_input import render_sidebar, sanitize_input
from steps.step2_llm_intent import extract_intent
from steps.step3_searchapi import fetch_results
from steps.step4_llm_match import match_and_format
from steps.step5_display import route_and_display

# Import session management utilities
from utils.session import init_session, get_history, append_message, clear_history

# ── LOAD ENVIRONMENT VARIABLES ────────────────────────────────────────────────
# This reads the .env file and loads ANTHROPIC_API_KEY and SEARCHAPI_KEY_1–4
# into the environment. Must be called BEFORE any code that uses those keys.
load_dotenv()


# ── PAGE CONFIGURATION ────────────────────────────────────────────────────────
# This MUST be the very first Streamlit command in the file.
# It sets the browser tab title, icon, and page layout.
st.set_page_config(
    page_title="NCR Real Estate Assistant",
    page_icon="🏠",
    layout="wide",               # "wide" uses the full browser width
    initial_sidebar_state="expanded"  # Sidebar is open when the app loads
)

# ── INITIALIZE SESSION STATE ──────────────────────────────────────────────────
# Sets up conversation history and preferences storage on first load.
# If the user hasn't refreshed the page, this does nothing (keeps existing data).
init_session()


# ─────────────────────────────────────────────────────────────────────────────
# HELPER FUNCTION — runs the full 5-step pipeline for any query
# ─────────────────────────────────────────────────────────────────────────────

def process_query(query: str, prefs: dict):
    """
    Runs the full pipeline (Steps 2–5) for a given user query.
    Called whether the query was typed by the user or generated from filters.

    Parameters:
    - query: the user's question (already sanitized)
    - prefs: current sidebar filter settings
    """

    # Show a spinner while the pipeline runs
    # (Steps 2–4 involve API calls which can take a few seconds)
    with st.spinner("Searching for the best answer…"):

        # ── STEP 2: Understand the question ───────────────────────────────
        # Haiku reads the question and prepares search keywords.
        # We pass the conversation history (minus the last message we just added)
        # so Haiku can follow the conversation context.
        history_without_last = get_history()[:-1]
        intent_data = extract_intent(
            query=query,
            preferences=prefs,
            conversation_history=history_without_last
        )

        # ── STEP 3: Fetch live property data ──────────────────────────────
        # SearchAPI searches Google using the keywords from Step 2.
        # No AI here — just a direct web request.
        keywords = intent_data.get("search_keywords", [query])
        search_results = fetch_results(keywords)

        # ── STEP 4: Match and format the answer ───────────────────────────
        # Haiku reads the search results and formats a structured JSON response.
        response = match_and_format(
            query=query,
            preferences=prefs,
            search_results=search_results,
            intent_data=intent_data
        )

    # ── STEP 5: Display the answer ────────────────────────────────────────
    # The route_and_display function picks the right component based on response type.
    # This runs OUTSIDE the spinner so the UI renders correctly.
    with st.chat_message("assistant"):
        route_and_display(response)

    # Save the assistant's text to conversation history
    # (We save only the text content, not the full JSON with markers/listings)
    append_message("assistant", response.get("content", ""))


# ─────────────────────────────────────────────────────────────────────────────
# STEP 1: RENDER THE SIDEBAR
# This builds the left panel with all 7 filter sections.
# It runs on every page rerun (every interaction).
# ─────────────────────────────────────────────────────────────────────────────

preferences, generate_clicked = render_sidebar()

# Save the current preferences to session state so they're available
# even after a page rerun (e.g., after sending a message)
st.session_state.preferences = preferences


# ─────────────────────────────────────────────────────────────────────────────
# MAIN CHAT AREA (right side — 3/4 of the screen)
# ─────────────────────────────────────────────────────────────────────────────

# ── APP HEADER ────────────────────────────────────────────────────────────────
col_title, col_clear = st.columns([6, 1])

with col_title:
    st.title("NCR Real Estate Assistant")
    st.caption(
        "Ask about properties, rental prices, commute costs, utilities, "
        "or use the filters on the left to start."
    )

with col_clear:
    # Clear chat button — resets the conversation history
    if st.button("🗑️ Clear", key="clear_btn", help="Start a new conversation"):
        clear_history()
        st.rerun()  # Rerun the page to reflect the cleared state

st.divider()


# ── DISPLAY EXISTING CHAT HISTORY ────────────────────────────────────────────
# Loop through all stored messages and display them using Streamlit's
# built-in st.chat_message() component.
# This runs on every page rerun to keep the conversation visible.
for message in get_history():
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# ── HANDLE "GENERATE FROM FILTERS" BUTTON ────────────────────────────────────
# When the user clicks the button in the sidebar, we build a natural language
# query from their filter settings and run it through the pipeline.
if generate_clicked:

    # Build the query string from current filter preferences
    prop = preferences.get("property_type", "property")
    city = preferences.get("city", "NCR").replace("Any city in NCR", "Metro Manila")
    offer = preferences.get("offer_type", "for rent").lower()
    budget = preferences.get("budget_rent", 30000)
    beds = preferences.get("bedrooms", "")
    workplace = preferences.get("workplace", "")
    commute = preferences.get("max_commute_mins", 45)
    household = preferences.get("household_type", "")
    solar = preferences.get("solar_priority", False)
    work_setup = preferences.get("work_setup", "")

    # Build a list of description phrases to join into a sentence
    parts = []
    if beds and beds != "Any":
        parts.append(f"{beds}")
    parts.append(f"{prop.lower()} {offer}")
    if city != "Metro Manila":
        parts.append(f"in {city}")
    else:
        parts.append("anywhere in NCR")
    if offer == "for rent":
        parts.append(f"with a max budget of ₱{budget:,}/month")
    if workplace and "remote" not in workplace.lower():
        parts.append(f"within {commute} minutes commute to {workplace}")
    if solar:
        parts.append("with solar panel eligibility")
    if household:
        parts.append(f"for a {household.lower()} household")
    if "wfh" in work_setup.lower() or "remote" in work_setup.lower():
        parts.append("(WFH setup prioritized)")

    # The full generated question
    generated_query = "FILTER_GENERATED: I'm looking for a " + ", ".join(parts) + ". What do you recommend?"
    # Clean version to show in the chat (without the internal tag)
    display_query = "I'm looking for a " + ", ".join(parts) + ". What do you recommend?"

    # Show the user's generated message in the chat
    with st.chat_message("user"):
        st.markdown(display_query)
    append_message("user", display_query)

    # Run the pipeline with the generated query
    process_query(generated_query, preferences)


# ── CHAT INPUT ────────────────────────────────────────────────────────────────
# st.chat_input() creates the message input bar at the bottom of the page.
# It returns the message text when the user presses Enter.
# 'prompt' will be None if the user hasn't submitted anything yet.
if prompt := st.chat_input("Ask me about NCR real estate…"):

    # ── SAFETY CHECK ──────────────────────────────────────────────────────
    # Run the message through our sanitization function (from Step 1).
    clean_query, is_safe = sanitize_input(prompt)

    if not is_safe:
        # Show a warning — do NOT run the pipeline for unsafe messages
        st.warning(
            "That message can't be processed. "
            "Please ask about Metro Manila real estate."
        )
    else:
        # Show the user's message in the chat immediately
        with st.chat_message("user"):
            st.markdown(clean_query)

        # Save the user message to history
        append_message("user", clean_query)

        # ── RUN THE FULL PIPELINE ──────────────────────────────────────────
        process_query(clean_query, preferences)
