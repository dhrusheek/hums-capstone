
"""
Ingestor agent definition.

This agent wraps the ingestion tools so you can talk to it in natural
language (via Gemini) and ask for the "next window" of pump telemetry,
preview a specific index, or summarise what's going on in a given batch.
"""

from __future__ import annotations

from typing import Optional

try:
    from google.adk.agents import LlmAgent  # type: ignore
    from google.adk.models.google_llm import Gemini  # type: ignore
    from google.genai import types as genai_types  # type: ignore
except Exception:  # pragma: no cover - allows import even if ADK isn't installed
    LlmAgent = object  # type: ignore
    Gemini = object  # type: ignore
    genai_types = None  # type: ignore

from tools.ingest_tools import get_next_window_state, get_window_by_index


def build_ingestor_agent(retry_config: Optional[object] = None) -> "LlmAgent":
    """Construct the ingestor LlmAgent.

    The important bit here is that we pass `get_next_window_state` and
    `get_window_by_index` as tools. ADK will convert their docstrings & type
    hints into a proper function-calling schema for Gemini.
    """
    if LlmAgent is object:
        raise RuntimeError(
            "google-adk is not installed. Run `pip install google-adk google-genai` "
            "in your environment before building agents."
        )

    model = Gemini(model="gemini-2.5-flash-lite", retry_options=retry_config)

    instruction = (
        "You are the *Ingestor Agent* for an electrical submersible pump HUMS "
        "system. Your job is to read synthetic time-series windows from the "
        "CSV dataset via your tools. Use `get_next_window_state` when the user "
        "asks for the next window in sequence. Use `get_window_by_index` when "
        "the user asks about a specific index. Always echo the index and a "
        "short natural-language summary of the key signals."
    )

    return LlmAgent(
        model=model,
        name="IngestorAgent",
        instruction=instruction,
        tools=[get_next_window_state, get_window_by_index],
    )
