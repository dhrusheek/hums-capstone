
    """
    Warning / notification agent definition.

    This agent sits at the end of the HUMS pipeline.  Its job is to turn a
    structured anomaly result into an operator-facing WhatsApp message and then
    call the `send_whatsapp_alert` tool to actually deliver (or log) it.
    """

    from __future__ import annotations

    from typing import Optional

    try:
        from google.adk.agents import LlmAgent  # type: ignore
        from google.adk.models.google_llm import Gemini  # type: ignore
    except Exception:  # pragma: no cover
        LlmAgent = object  # type: ignore
        Gemini = object  # type: ignore

    from tools.notify_tools import send_whatsapp_alert


    def build_warning_agent(retry_config: Optional[object] = None) -> "LlmAgent":
        """Construct the warning / notification agent.

        You typically pass a JSON object containing anomaly metadata and a
        target phone number, and let this agent compose the final WhatsApp
        message body + call the `send_whatsapp_alert` tool.
        """
        if LlmAgent is object:
            raise RuntimeError(
                "google-adk is not installed. Run `pip install google-adk google-genai` "
                "in your environment before building agents."
            )

        model = Gemini(model="gemini-2.5-flash-lite", retry_options=retry_config)

        instruction = (
            "You are the *Warning Agent* in an electrical submersible pump HUMS "
            "system. Given a JSON payload containing:
"
            "  - the anomaly probability,
"
            "  - whether the window is anomalous,
"
            "  - a short diagnosis label,
"
            "  - and the operator's phone number,
"
            "compose a clear, calm, professional WhatsApp message. Then call the "
            "`send_whatsapp_alert` tool with the phone number and the message.

"
            "Tone guidelines: be concise, avoid panic-inducing language, and include "
            "one or two next steps (for example, 'schedule inspection within 24h')."
        )

        return LlmAgent(
            model=model,
            name="WarningAgent",
            instruction=instruction,
            tools=[send_whatsapp_alert],
        )
