
    """
    Processing agent definition.

    This agent is responsible for HUMS reasoning: given a single telemetry
    window, it calls the `score_pump_window` tool to obtain an anomaly
    probability and then produces a *human-readable* diagnosis.

    In the capstone report you can highlight that this is a Gemini agent
    performing "AI on top of AI": a classic expert-LLM-with-ML-tools pattern.
    """

    from __future__ import annotations

    from typing import Optional

    try:
        from google.adk.agents import LlmAgent  # type: ignore
        from google.adk.models.google_llm import Gemini  # type: ignore
    except Exception:  # pragma: no cover
        LlmAgent = object  # type: ignore
        Gemini = object  # type: ignore

    from tools.scoring_tools import score_pump_window


    def build_processing_agent(retry_config: Optional[object] = None) -> "LlmAgent":
        """Construct the processing / HUMS agent.

        The agent is instructed to *always* call the `score_pump_window` tool
        when it needs a formal anomaly score, and only then generate its prose
        explanation for the operator.
        """
        if LlmAgent is object:
            raise RuntimeError(
                "google-adk is not installed. Run `pip install google-adk google-genai` "
                "in your environment before building agents."
            )

        model = Gemini(model="gemini-2.5-flash", retry_options=retry_config)

        instruction = (
            "You are the *Processing Agent* for an electrical submersible pump HUMS "
            "system. You receive one time window of telemetry encoded as JSON. "
            "Your first job is to call the `score_pump_window` tool to obtain a "
            "numerical anomaly probability and a machine-readable label. Only "
            "after you have called the tool should you speak to the user.

"
            "In your final answer you must:
"
            "1. State clearly whether the window is NORMAL or ANOMALOUS.
"
            "2. Quote the anomaly probability as a percentage with one decimal place.
"
            "3. Provide a concise engineering diagnosis and, if anomalous, a short "
            "checklist of recommended actions.
"
            "4. Avoid hand-waving or guessing; always base your claims on the tool result."
        )

        return LlmAgent(
            model=model,
            name="ProcessingAgent",
            instruction=instruction,
            tools=[score_pump_window],
        )
