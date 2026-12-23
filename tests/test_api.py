"""Unit & Integration tests cho SQLite IncidentStore và FastAPI endpoints."""

from pathlib import Path
from fastapi.testclient import TestClient

from pulse_iot.app import create_app


def test_health_and_telemetry_tick(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "health.db", seed=42)
    client = TestClient(app)

    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["incident_count"] == 0

    t = client.get("/api/telemetry/tick")
    assert t.status_code == 200
    assert t.json()["reading"]["tick"] == 1
    assert t.json()["detection"]["status"] == "NORMAL"


def test_analyze_valid_and_reject_invalid_bounds(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "analyze.db", seed=42)
    client = TestClient(app)
    for _ in range(15):
        client.get("/api/telemetry/tick")

    payload = {
        "node_id": "ESP32-LAB",
        "timestamp_ms": 1700000099000,
        "tick": 99,
        "fault_mode": "normal",
        "temperature_c": 80.5,
        "vibration_rms_g": 0.21,
        "current_a": 4.2,
        "voltage_v": 23.9,
    }
    res = client.post("/api/telemetry/analyze", json=payload)
    assert res.status_code == 200
    assert res.json()["status"] == "CRITICAL"

    bad = dict(payload, temperature_c=999.0)
    assert client.post("/api/telemetry/analyze", json=bad).status_code == 422


def test_deduplicates_rapid_consecutive_anomalies(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "dedup.db", seed=17)
    client = TestClient(app)
    for _ in range(15):
        client.get("/api/telemetry/tick")

    client.post("/api/simulator/fault", json={"fault_mode": "bearing_wear"})
    for _ in range(25):
        client.get("/api/telemetry/tick")

    inc1 = client.get("/api/incidents?limit=50").json()["incidents"]
    assert len(inc1) == 1
    assert inc1[0]["fault_mode"] == "bearing_wear"

    client.post("/api/simulator/fault", json={"fault_mode": "normal"})
    client.get("/api/telemetry/tick")
    client.post("/api/simulator/fault", json={"fault_mode": "voltage_sag"})
    for _ in range(5):
        client.get("/api/telemetry/tick")

    inc2 = client.get("/api/incidents?limit=50").json()["incidents"]
    assert len(inc2) == 2
    assert inc2[0]["fault_mode"] == "voltage_sag"


def test_diagnose_endpoint_returns_report(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "diag.db", seed=9)
    client = TestClient(app)
    for _ in range(15):
        client.get("/api/telemetry/tick")
    client.post("/api/simulator/fault", json={"fault_mode": "overheat"})
    for _ in range(12):
        client.get("/api/telemetry/tick")

    diag = client.post("/api/diagnose", json={})
    assert diag.status_code == 200
    assert diag.json()["severity"] in ("WARNING", "CRITICAL")
    assert len(diag.json()["recommended_actions"]) >= 2
