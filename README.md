
# HUMS Capstone – ESP32 + Electrical Submersible Pump

This repository is a **freestyle capstone** built around the Kaggle / Google
5‑Day AI Agents Intensive. It shows how to combine:

- a time‑series dataset of pump telemetry,
- a classical anomaly‑detection model,
- and three Gemini / ADK agents wired together with tools.

The three agents:

1. **Ingestor Agent** (`agents/ingestor_agent.py`)
   - Uses tools from `tools/ingest_tools.py` to read windows from
     `data/pump_anomaly_windows.csv`.
   - Think of it as the “digital twin” of an ESP32 node sitting on the pump
     and streaming data up to the cloud.

2. **Processing Agent** (`agents/processing_agent.py`)
   - Exposes the trained HUMS model via the `score_pump_window` tool
     from `tools/scoring_tools.py`.
   - Calls the tool to get an anomaly probability and then generates a
     human‑readable diagnosis for the maintenance engineer.

3. **Warning Agent** (`agents/warning_agent.py`)
   - Uses the `send_whatsapp_alert` tool from `tools/notify_tools.py` to
     send (or simulate) WhatsApp alerts when an anomaly is detected.
   - It focuses on message tone, clarity, and next‑step recommendations.

The pipeline is intentionally modular so you can explain it in terms of
**Agentic AI design patterns**: tools, sessions, memory, and multi‑agent
workflows.

---

## 1. Project Layout

```text
hums-capstone/
├── data/
│   └── pump_anomaly_windows.csv   # <– add your dataset here
├── models/
│   └── pump_failure_model.joblib  # <– trained anomaly model (optional)
├── tools/
│   ├── ingest_tools.py            # CSV → streaming windows
│   ├── scoring_tools.py           # model wrapper / HUMS score
│   └── notify_tools.py            # WhatsApp (or log) alerts
├── agents/
│   ├── ingestor_agent.py          # Gemini + ingestion tools
│   ├── processing_agent.py        # Gemini + scoring tool
│   └── warning_agent.py           # Gemini + notification tool
├── main.py                        # orchestration / demos
└── README.md
```

You can leave `data/` and `models/` empty for now – only the Python code is
required to understand the architecture. For a real run you will add:

- `data/pump_anomaly_windows.csv` – the time‑series window dataset.
- `models/pump_failure_model.joblib` – any scikit‑learn style model.

---

## 2. Python Environment

Minimum packages for the **non‑agent** CLI demo:

```bash
pip install pandas joblib
```

Additional packages for the **full agent** demo (Gemini + ADK):

```bash
pip install google-adk google-genai pandas joblib
```

Also set your Gemini API key (same as the Kaggle workshop):

```bash
export GOOGLE_API_KEY="YOUR_API_KEY_HERE"
```

For WhatsApp integration you *optionally* provide Twilio / Meta credentials
and edit `tools/notify_tools.py`. By default it simply logs messages to
`notifications.log` so the pipeline is demonstrable without real SMS.

---

## 3. How to Run

### 3.1 Pure Python HUMS demo (no LLMs)

1. Place `pump_anomaly_windows.csv` into `data/`.
2. (Optional but recommended) Put a trained model into `models/` as
   `pump_failure_model.joblib`. If this is missing, a simple heuristic is
   used so you can still test the flow.
3. Optionally set a target phone number:

   ```bash
   export HUMS_OPERATOR_PHONE="+911234567890"
   ```

4. Run:

   ```bash
   python main.py --mode cli
   ```

The script will iterate over each window, print the raw data, score it with
the HUMS model, and log a WhatsApp‑style alert whenever `is_anomaly=True`.

### 3.2 Full multi‑agent demo (Gemini + ADK)

1. Install ADK + Gemini client as above and set `GOOGLE_API_KEY`.
2. Run:

   ```bash
   python main.py --mode agents
   ```

This demonstrates one complete pass through the agent pipeline:

- Ingestor agent reads a window and summarises it.
- Processing agent diagnoses that window using the model tool.
- Warning agent composes an alert and calls the WhatsApp tool.

The multi‑agent communication uses the **same patterns** you saw in the
Kaggle 5‑day workshop: function tools, sessions, and tool‑driven reasoning.

---

## 4. How this maps to the ESP32 + Pump HUMS concept

- On the **edge**, an ESP32 (or STM32) board streams telemetry packets
  (pressure, current, vibration, temperature) from the submersible pump.
- Those packets are aggregated into windows and sent upstream (MQTT / HTTP).
- In the **cloud**, the ingestion agent simulates that stream by reading
  rows from the CSV and handing them to the HUMS model.
- The processing agent wraps the model and provides explainable diagnoses.
- The warning agent closes the loop with human operators via WhatsApp.

For the capstone report you can explicitly link these pieces to:

- **Day 1–2**: tools, tool‑calling, and best practices.
- **Day 3**: sessions / memory (you can extend this with ADK MemoryService).
- **Day 4**: observability (add logging / tracing around tool calls).
- **Day 5**: multi‑agent / Agent‑to‑Agent orchestration (our three agents).

---

## 5. Next Ideas

Some extensions you can mention (or implement) if time permits:

- Use ADK `InMemoryMemoryService` or Vertex AI Memory Bank to remember
  long‑term statistics per pump (e.g., “Pump #7 has had 3 anomalies in 24h”).
- Expose the whole thing as an HTTP agent endpoint using A2A so other
  systems can call it as a single tool.
- Replace the heuristic fallback with a proper time‑series model
  (isolation forest, autoencoder, or gradient boosting).
- Stream results into a small dashboard (Streamlit or a simple React UI).

This repo is intentionally **opinionated but lightweight** so you can adapt
it quickly to the expectations of the freestyle track.
