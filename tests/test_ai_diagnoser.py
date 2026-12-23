"""Unit tests cho AIDiagnoser (Rule Fallback + Gemini 4 Structured Output)."""

import json
from types import SimpleNamespace

from pulse_iot.ai_diagnoser import AIDiagnoser
from pulse_iot.detector import RollingAnomalyDetector
from pulse_iot.models import SensorReading
from pulse_iot.simulator import MotorTelemetrySimulator


def _sample(temp: float, vib: float, curr: float, volt: float):
    det = RollingAnomalyDetector(window_size=30, min_samples=12)
    sim = MotorTelemetrySimulator(seed=42)
    for _ in range(18):
        det.evaluate(sim.next_reading())
    r = SensorReading(
        node_id="ESP32-MOTOR-01",
        timestamp_ms=1_700_000_050_000,
        tick=19,
        fault_mode="normal",
        temperature_c=temp,
        vibration_rms_g=vib,
        current_a=curr,
        voltage_v=volt,
    )
    return r, det.evaluate(r)


def test_rule_fallback_matches_learner_physics_logic() -> None:
    diag = AIDiagnoser(api_key="")
    assert diag.is_gemini_configured() is False

    # 1. Sụt áp
    r1, d1 = _sample(temp=45.0, vib=0.2, curr=3.0, volt=18.5)
    assert "sụt áp" in diag.diagnose(r1, d1).root_cause.lower()

    # 2. Quá nhiệt thật (nhiệt cao + dòng cao)
    r2, d2 = _sample(temp=78.0, vib=0.3, curr=4.2, volt=23.9)
    assert "quá nhiệt" in diag.diagnose(r2, d2).root_cause.lower()

    # 3. Trôi cảm biến (nhiệt cao + dòng bình thường)
    r3, d3 = _sample(temp=70.0, vib=0.2, curr=2.3, volt=24.0)
    assert "trôi chuẩn" in diag.diagnose(r3, d3).root_cause.lower()


def test_gemini_live_structured_output_contract() -> None:
    captured = {}

    class FakeInteractions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(
                output_text=json.dumps({
                    "root_cause": "Mòn vòng bi trục chính",
                    "severity": "CRITICAL",
                    "confidence": 0.92,
                    "physical_explanation": "Độ rung RMS vọt cao.",
                    "recommended_actions": ["Giảm tải động cơ.", "Kiểm tra bạc đạn."],
                }),
                usage=SimpleNamespace(input_tokens=250, output_tokens=110),
            )

    diag = AIDiagnoser(api_key="AIzaSyFakeValidLengthKey1234", client=SimpleNamespace(interactions=FakeInteractions()))
    r, d = _sample(temp=47.0, vib=1.2, curr=2.6, volt=23.9)
    rep = diag.diagnose(r, d)

    assert captured["model"] == "gemini-4-hydrogen"
    assert captured["response_format"]["mime_type"] == "application/json"
    assert rep.source_mode == "gemini_live"
