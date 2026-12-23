# PulseIoT

**Live Demo:** [https://pulse-iot.netlify.app/](https://pulse-iot.netlify.app/) · **GitHub:** [bykatbuilds/pulse-iot](https://github.com/bykatbuilds/pulse-iot)

**PulseIoT** is a real-time monitoring console for 4-channel industrial motor telemetry (temperature, RMS vibration, current, and supply voltage). It detects anomalies with a **gated rolling Z-score + EWMA** algorithm and diagnoses root causes via **Gemini 4 (`google-genai` Interactions API)** with a deterministic physics-rule fallback.

The project runs in **Dual-Mode**:
- **Live Python API (Local):** Streams readings from a physics-based ESP32 motor simulator (`simulator.py`) or a USB Serial JSON bridge (`serial_bridge.py`), validates input with Pydantic, scores anomalies in FastAPI, stores deduplicated incidents in SQLite, and returns structured JSON reports from Gemini 4. When `GEMINI_API_KEY` is unset, the app falls back to its built-in physics rule engine.
- **Static Web Demo (Public):** The `web/` console automatically detects when no local Python backend is reachable and switches to an in-browser physics and Z-score engine. `netlify.toml` is included for zero-cost static hosting on Netlify or Cloudflare Pages.

---

## Verified Benchmark

Measured locally on Windows 11 / Python 3.14 using `scripts/run_eval_benchmark.py` (600 labeled ticks, `seed=42`, evaluated after a 12-tick warmup window):

| Metric | Result |
| :--- | :--- |
| Evaluated samples | `588` (`TP=200`, `FP=5`, `FN=0`, `TN=383`) |
| Precision | `97.56%` |
| Recall | `100.00%` |
| F1-Score | `98.77%` |
| Detection latency (p50 / p95) | `0.0209 ms` / `0.0220 ms` |
| Automated test suite (`pytest`) | `13 passed` |

---

## Architecture

```text
[ESP32 Serial / Motor Simulator]
       │  (SensorReading: temp_c, vibration_rms_g, current_a, voltage_v)
       ▼
[Pydantic Validation Gate — models.py]
       │
       ▼
[Gated Rolling Z-Score + EWMA — detector.py]
       ├──► (WARNING / CRITICAL) ──► [SQLite IncidentStore — storage.py]
       └──► [Gemini 4 Hydrogen / Physics Rule Fallback — ai_diagnoser.py]
       │
       ▼
[FastAPI REST API — app.py] ◄──► [Industrial Dark Bento Console — web/]
```

```text
pulse-iot/
├── src/pulse_iot/
│   ├── models.py          # Pydantic schemas & physical sensor bounds
│   ├── simulator.py       # Thermal-inertia motor simulator + 4 fault modes
│   ├── serial_bridge.py   # Safe JSON line parser for ESP32 USB Serial
│   ├── detector.py        # Gated rolling Z-score + EWMA anomaly detector
│   ├── ai_diagnoser.py    # Gemini 4 structured output + physics-rule fallback
│   ├── storage.py         # SQLite incident logger with episode deduplication
│   └── app.py             # FastAPI backend & static web console host
├── web/                   # Dual-Mode Industrial Dark Bento Console
├── scripts/
│   └── run_eval_benchmark.py
├── tests/                 # Unit & integration tests (pytest)
├── design-system/         # Design tokens generated for the dark telemetry UI
├── assets/                # SVG logo & HTML hero banner template
└── netlify.toml           # Static demo deployment config
```

---

## Quickstart

```powershell
# 1. Create a virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Run tests and reproduce the benchmark
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/run_eval_benchmark.py

# 3. Start the server (open http://127.0.0.1:8000 and /docs)
.\.venv\Scripts\python.exe -m uvicorn pulse_iot.app:app --app-dir src --port 8000
```

*(Optional)* Copy `.env.example` to `.env` and set `GEMINI_API_KEY` to enable live diagnosis with `gemini-4-hydrogen`. Without a key, the app runs completely on `physics-rule-engine-v1`.

---

## Key Engineering Details

- **Baseline Gating (`detector.py`):** Anomalous readings are excluded from the rolling `deque(maxlen=40)` healthy window so sustained faults do not pull the rolling mean upward and silence alerts.
- **Zero-Variance Guard (`MIN_STD_FLOOR`):** Each channel enforces a physical minimum standard deviation floor to prevent `ZeroDivisionError` when a sensor output stays flat.
- **Thermal Overload vs. Sensor Drift:** Both raise reported temperature, but `overheat` pushes motor current above `3.5 A` under load while `sensor_drift` leaves current and vibration at baseline.
- **API & Storage Safety:** Secrets live in `.env` (git-ignored), SQLite queries are parameterized (`?`) to prevent SQL injection, and incident logging deduplicates consecutive ticks within the same fault episode.

---

## Development Notes

Built as a learning-focused Embedded/IoT-to-AIoT project. Core validation rules, fault-mode physics logic, anomaly-detection concepts, and FastAPI endpoint design were studied hands-on, with AI assistance used for scaffolding parts of the web UI/CSS, tests, and documentation formatting.
