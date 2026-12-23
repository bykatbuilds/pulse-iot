"""Ứng dụng Web Backend FastAPI cho hệ thống PulseIoT.

Khởi chạy ở máy local:
    .venv\\Scripts\\python.exe -m uvicorn pulse_iot.app:app --app-dir src --reload --port 8000

Sau đó mở trình duyệt:
    - Bảng điều khiển trực quan: http://127.0.0.1:8000
    - Tài liệu Swagger API tự động: http://127.0.0.1:8000/docs
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from pulse_iot.ai_diagnoser import AIDiagnoser
from pulse_iot.detector import RollingAnomalyDetector
from pulse_iot.models import (
    DetectionResult,
    DiagnoseRequest,
    DiagnosisReport,
    FaultSwitchRequest,
    SensorReading,
)
from pulse_iot.simulator import MotorTelemetrySimulator
from pulse_iot.storage import IncidentStore

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = PROJECT_ROOT / "web"


def create_app(db_path: str | Path | None = None, seed: int | None = None) -> FastAPI:
    """Tạo instance FastAPI độc lập (giúp chạy test song song sạch sẽ không đụng DB thật)."""
    application = FastAPI(
        title="PulseIoT — AIoT Telemetry & Anomaly Console API",
        version="1.0.0",
        description="Real-time ESP32 Motor Telemetry, Gated Z-Score Anomaly Detection & Gemini 4 Root-Cause Diagnosis.",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    node_id = os.getenv("PULSE_NODE_ID", "ESP32-MOTOR-01")
    resolved_db = db_path or os.getenv("PULSE_DB_PATH", str(PROJECT_ROOT / "pulse_incidents.db"))

    simulator = MotorTelemetrySimulator(node_id=node_id, seed=seed)
    detector = RollingAnomalyDetector()
    diagnoser = AIDiagnoser()
    store = IncidentStore(db_path=resolved_db)

    application.state.simulator = simulator
    application.state.detector = detector
    application.state.diagnoser = diagnoser
    application.state.store = store
    application.state.last_reading = None
    application.state.last_detection = None

    @application.get("/api/health")
    def get_health() -> dict[str, object]:
        return {
            "status": "ok",
            "node_id": simulator.node_id,
            "tick": simulator.tick,
            "fault_mode": simulator.fault_mode,
            "gemini_configured": diagnoser.is_gemini_configured(),
            "model_name": diagnoser.model_name if diagnoser.is_gemini_configured() else "physics-rule-engine-v1",
            "incident_count": store.count(),
        }

    @application.get("/api/telemetry/tick")
    def telemetry_tick() -> dict[str, object]:
        reading = simulator.next_reading()
        detection = detector.evaluate(reading)
        logged = store.record_if_needed(reading, detection)

        application.state.last_reading = reading
        application.state.last_detection = detection

        return {
            "reading": reading.model_dump(),
            "detection": detection.model_dump(),
            "incident_logged": logged,
            "incident_count": store.count(),
        }

    @application.post("/api/telemetry/analyze", response_model=DetectionResult)
    def analyze_external_reading(reading: SensorReading) -> DetectionResult:
        detection = detector.evaluate(reading)
        store.record_if_needed(reading, detection)
        application.state.last_reading = reading
        application.state.last_detection = detection
        return detection

    @application.post("/api/simulator/fault")
    def switch_fault(req: FaultSwitchRequest) -> dict[str, object]:
        if req.reset_baseline:
            simulator.reset()
            detector.reset()
        simulator.set_fault(req.fault_mode)
        store.notify_mode_change(req.fault_mode)
        return {
            "status": "updated",
            "fault_mode": simulator.fault_mode,
            "reset_baseline": req.reset_baseline,
        }

    @application.post("/api/diagnose", response_model=DiagnosisReport)
    def diagnose_anomaly(req: DiagnoseRequest) -> DiagnosisReport:
        reading = req.reading or application.state.last_reading
        detection = req.detection or application.state.last_detection

        if reading is None or detection is None:
            reading = simulator.next_reading()
            detection = detector.evaluate(reading)
            application.state.last_reading = reading
            application.state.last_detection = detection

        return diagnoser.diagnose(reading, detection)

    @application.get("/api/incidents")
    def get_incidents(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, object]:
        return {
            "count": store.count(),
            "incidents": store.list_recent(limit=limit),
        }

    @application.post("/api/incidents/clear")
    def clear_incidents() -> dict[str, str]:
        store.clear()
        return {"status": "cleared"}

    # Mount tài nguyên tĩnh cho Web Console (`web/`)
    if (WEB_DIR / "styles").exists():
        application.mount("/styles", StaticFiles(directory=WEB_DIR / "styles"), name="styles")
    if (WEB_DIR / "js").exists():
        application.mount("/js", StaticFiles(directory=WEB_DIR / "js"), name="js")
    if (WEB_DIR / "assets").exists():
        application.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

    @application.get("/", response_model=None)
    def serve_console() -> FileResponse | JSONResponse:
        index_file = WEB_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse({"message": "PulseIoT API is running."})

    return application


app = create_app()
