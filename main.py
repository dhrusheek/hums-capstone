
    """
    HUMS capstone: end-to-end orchestration script.

    This file wires together:
      - the ingestion tools,
      - the scoring tools,
      - and (optionally) the Gemini agents defined under `agents/`.

    You can run it in two ways:

        python main.py --mode cli

    Simple CLI loop that steps through windows in the CSV, scores them with
    the Python model, and (for anomalous windows) fires a WhatsApp-style
    notification via the notify tool.

        python main.py --mode agents

    High-level demo that shows how the three ADK agents can collaborate on a
    **single** window using natural-language prompts plus tool calls. This
    requires GOOGLE_API_KEY and `pip install google-adk google-genai`.
    """

    from __future__ import annotations

    import argparse
    import json
    import os
    from pathlib import Path
    from typing import Any, Dict, Optional

    from tools.ingest_tools import get_next_window_state
    from tools.scoring_tools import score_pump_window
    from tools.notify_tools import send_whatsapp_alert


    # -------------------------------------------------------------------------
    # Helper functions (pure Python path)
    # -------------------------------------------------------------------------


    def iter_windows():
        """Yield windows one by one using the ingestion tool state machine."""
        state: Optional[Dict[str, Any]] = None
        while True:
            result = get_next_window_state(state)
            if result["is_last"] and result["window"] is None:
                break
            if result["window"] is None:
                break
            yield result["index"], result["window"]
            state = result["state"]


    def run_cli_loop() -> None:
        """Simple CLI demo without any Gemini dependency.

        This is the most robust mode to show to faculty because it does not
        require external APIs; it proves that the HUMS logic and notification
        story works purely as Python tooling.
        """
        print("🚀 HUMS CLI demo starting")
        print("Reading windows from data/pump_anomaly_windows.csv
")

        phone = os.getenv("HUMS_OPERATOR_PHONE", "+911234567890")
        print(f"Operator phone for alerts: {phone}")
        print("Press Ctrl+C to stop.
")

        try:
            for idx, window in iter_windows():
                print(f"--- Window #{idx} --------------------------------------")
                print(json.dumps(window, indent=2)[:800])

                result = score_pump_window(window)
                prob = result["anomaly_probability"]
                is_anom = result["is_anomaly"]
                label = result["diagnosis_label"]

                print(f"
Model anomaly probability: {prob:.3f}  |  label={label}")

                if is_anom:
                    msg = (
                        f"ALERT: Pump window #{idx} flagged as ANOMALOUS "
                        f"(p={prob:.2%}, label={label}). "
                        "Please review HUMS dashboard and schedule inspection."
                    )
                    send_whatsapp_alert(phone, msg)
                else:
                    print("Window appears normal. No alert sent.")

                print()
        except KeyboardInterrupt:
            print("
👋 Stopped by user.")


    # -------------------------------------------------------------------------
    # Agent-based demo (optional)
    # -------------------------------------------------------------------------


    async def run_agent_demo() -> None:
        """Demonstrate three-agent collaboration on a single window.

        Flow:

        1. Ingestor agent fetches the next window and summarises it.
        2. Processing agent receives the raw JSON and returns a HUMS diagnosis.
        3. Warning agent turns that into a WhatsApp message and calls the tool.
        """
        try:
            from google.adk.sessions import InMemorySessionService  # type: ignore
            from google.adk.runners import Runner  # type: ignore
            from google.genai import types as genai_types  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "Agent demo requires `google-adk` and `google-genai`.
"
                "Install them with:

"
                "    pip install google-adk google-genai
"
            ) from exc

        from agents.ingestor_agent import build_ingestor_agent
        from agents.processing_agent import build_processing_agent
        from agents.warning_agent import build_warning_agent

        app_name = "HUMSCapstone"
        user_id = "local_operator"

        session_service = InMemorySessionService()
        phone = os.getenv("HUMS_OPERATOR_PHONE", "+911234567890")

        # 1) Ingestor agent gets the next window
        ingestor_agent = build_ingestor_agent()
        ingestor_runner = Runner(
            agent=ingestor_agent,
            app_name=app_name,
            session_service=session_service,
        )

        result = get_next_window_state(None)
        if result["window"] is None:
            raise RuntimeError("CSV appears to be empty. Add data and retry.")
        window = result["window"]
        idx = result["index"]

        user_content = genai_types.Content(
            role="user",
            parts=[
                genai_types.Part(
                    text=(
                        "Fetch the *first* window from your ingestion tool and "
                        "briefly summarise it. Then echo the JSON window.

"
                        "This is for an electrical submersible pump HUMS demo."
                    )
                )
            ],
        )

        print("🧾 Ingestor agent turn:
")
        async for event in ingestor_runner.run_async(
            user_id=user_id,
            session_id=f"ingest-{idx}",
            new_message=user_content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                print(event.content.parts[0].text or "")

        # 2) Processing agent diagnoses the same raw window
        processing_agent = build_processing_agent()
        processing_runner = Runner(
            agent=processing_agent,
            app_name=app_name,
            session_service=session_service,
        )

        window_json = json.dumps(window)
        proc_content = genai_types.Content(
            role="user",
            parts=[
                genai_types.Part(
                    text=(
                        "Here is a single telemetry window as JSON. Use your "
                        "`score_pump_window` tool and then provide a HUMS "
                        "diagnosis for the operator.

"
                        f"```json\n{window_json}\n```"
                    )
                )
            ],
        )

        print("\n⚙️  Processing agent turn:
")
        last_proc_text = ""
        async for event in processing_runner.run_async(
            user_id=user_id,
            session_id=f"proc-{idx}",
            new_message=proc_content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                last_proc_text = event.content.parts[0].text or ""
                print(last_proc_text)

        # For the warning agent we still want a structured view, so we also call
        # the Python scoring tool directly.
        score = score_pump_window(window)

        # 3) Warning agent composes the WhatsApp text + calls the tool
        warning_agent = build_warning_agent()
        warning_runner = Runner(
            agent=warning_agent,
            app_name=app_name,
            session_service=session_service,
        )

        payload = {
            "index": idx,
            "phone_number": phone,
            "anomaly_probability": score["anomaly_probability"],
            "is_anomaly": score["is_anomaly"],
            "diagnosis_label": score["diagnosis_label"],
        }

        payload_json = json.dumps(payload)
        warn_content = genai_types.Content(
            role="user",
            parts=[
                genai_types.Part(
                    text=(
                        "You are given a JSON payload describing a HUMS anomaly "
                        "decision plus the operator phone number. Compose a "
                        "short WhatsApp message and call `send_whatsapp_alert` "
                        "with that number and message.

"
                        f"```json\n{payload_json}\n```"
                    )
                )
            ],
        )

        print("\n📱 Warning agent turn:
")
        async for event in warning_runner.run_async(
            user_id=user_id,
            session_id=f"warn-{idx}",
            new_message=warn_content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                print(event.content.parts[0].text or "")


    # -------------------------------------------------------------------------
    # Entry point
    # -------------------------------------------------------------------------


    def parse_args() -> argparse.Namespace:
        parser = argparse.ArgumentParser(description="HUMS capstone orchestrator")
        parser.add_argument(
            "--mode",
            choices=["cli", "agents"],
            default="cli",
            help="Run pure-Python CLI demo or full ADK agents demo.",
        )
        return parser.parse_args()


    if __name__ == "__main__":
        args = parse_args()
        if args.mode == "cli":
            run_cli_loop()
        else:
            import asyncio

            asyncio.run(run_agent_demo())
