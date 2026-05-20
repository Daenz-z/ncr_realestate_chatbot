# steps/step4_llm_match.py
# PURPOSE: Second (and final) Claude Haiku call — match results and format answer.
#
# By this point we have:
#   - The user's original question
#   - Their sidebar preferences
#   - Real search results from Google (via SearchAPI in Step 3)
#
# Haiku's job here is to:
#   1. Read the search results
#   2. Match what's relevant to the user's needs
#   3. Decide what TYPE of answer to give (map? comparison? TMC? links?)
#   4. Return a structured JSON response for Step 5 to display
#
# This is the "chef" step — Haiku takes raw ingredients (search results)
# and turns them into a well-presented dish (the final answer).
#
# API KEY USED: ANTHROPIC_API_KEY (same key as Step 2, same client)
# WHO OWNS THIS FILE: Member 2 (LLM Layer)

import anthropic
import json
from dotenv import load_dotenv

from config.prompts import MATCH_PROMPT

# Load API keys from .env
load_dotenv()

# Same Anthropic client — reuses the ANTHROPIC_API_KEY from environment
client = anthropic.Anthropic()


def match_and_format(
    query: str,
    preferences: dict,
    search_results: list,
    intent_data: dict
) -> dict:
    """
    Sends user preferences + live search results to Haiku for matching and formatting.

    Parameters:
    - query: the user's original question
    - preferences: current sidebar filter settings (from Step 1)
    - search_results: list of results from SearchAPI (from Step 3)
    - intent_data: what Haiku understood in Step 2 (intent, expected response type, etc.)

    Returns: a typed JSON dict. Examples:
      {"type": "text", "content": "Here is what I found..."}
      {"type": "links", "content": "...", "listings": [...]}
      {"type": "tmc", "content": "...", "breakdown": {...}}
    """

    # ── BUILD THE CONTEXT PACKAGE ─────────────────────────────────────────
    # We bundle everything together and send it to Haiku in one message.
    # This is the RAG pattern:
    #   R = Retrieval (SearchAPI fetched the data in Step 3)
    #   A = Augmented  (we add the data to the Haiku prompt)
    #   G = Generation (Haiku generates an answer using that data)
    context = {
        "user_query": query,
        "user_preferences": preferences,
        "expected_response_type": intent_data.get("response_type", "text"),
        # Limit to 8 results so the prompt stays focused and manageable
        "search_results": search_results[:8]
    }

    # json.dumps() converts the Python dict to a JSON-formatted string.
    # ensure_ascii=False allows Philippine Peso ₱ and other special characters.
    context_str = json.dumps(context, ensure_ascii=False)

    # ── CALL CLAUDE HAIKU ─────────────────────────────────────────────────
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,        # More tokens than Step 2 — Haiku needs room to write
                                    # a full response with nested JSON fields
            system=MATCH_PROMPT,   # Our detailed instructions with 9 layers + output schemas
            messages=[{
                "role": "user",
                "content": context_str
            }]
        )

        raw_text = response.content[0].text.strip()

        # ── CLEAN UP THE RESPONSE TEXT ────────────────────────────────────
        # Sometimes Haiku wraps its JSON in markdown code blocks like:
        # ```json
        # { ... }
        # ```
        # We strip those off before parsing.
        if raw_text.startswith("```"):
            # Remove the opening ``` and optional "json" label
            lines = raw_text.split("\n")
            lines = [l for l in lines if not l.strip().startswith("```")]
            raw_text = "\n".join(lines).strip()

        # json.loads() converts the JSON string to a Python dictionary
        result = json.loads(raw_text)
        return result

    except json.JSONDecodeError:
        # Haiku returned something that isn't valid JSON.
        # Return a safe text response so the app doesn't crash.
        fallback_text = response.content[0].text if 'response' in locals() else \
            "I found some information but had trouble formatting it. Could you try asking again?"
        return {
            "type": "text",
            "content": fallback_text
        }

    except Exception:
        # Catch any other error (network issue, API timeout, etc.)
        return {
            "type": "text",
            "content": "I'm having trouble connecting right now. Please try again in a moment."
        }
