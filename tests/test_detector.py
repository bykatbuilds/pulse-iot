"""Unit tests cho Bộ phát hiện bất thường RollingAnomalyDetector."""

from pulse_iot.detector import RollingAnomalyDetector
from pulse_iot.models import SensorReading
from pulse_iot.simulator import MotorTelemetrySimulator


def _make_reading(tick: int, temp: float = 44.5, vib: float = 0.18, curr: float = 2.35, volt: float = 24.0) -> SensorReading:
    return SensorReading(
        node_id="ESP32-TEST",
        timestamp_ms=1_700_000_000_000 + tick * 100,
        tick=tick,
        fault_mode="normal",
        temperature_c=temp,
        vibration_rms_g=vib,
        current_a=curr,
        voltage_v=volt,
    )


def test_detector_handles_warmup_and_zero_variance_without_crash() -> None:
    detector = RollingAnomalyDetector(window_size=30, min_samples=10)
    for tick in range(1, 20):
        res = detector.evaluate(_make_reading(tick))
        assert res.status == "NORMAL"
        assert res.max_z_score == 0.0
    assert res.warmup_progress == 1.0


def test_detector_flags_critical_spike_after_warmup() -> None:
    detector = RollingAnomalyDetector(window_size=40, min_samples=12)
    sim = MotorTelemetrySimulator(seed=42)
    for _ in range(20):
        assert detector.evaluate(sim.next_reading()).status == "NORMAL"

    spike = _make_reading(tick=21, vib=1.15)
    crit = detector.evaluate(spike)
    assert crit.status == "CRITICAL"
    assert "vibration_rms_g" in crit.triggered_channels


def test_detector_does_not_absorb_sustained_fault_into_baseline() -> None:
    detector = RollingAnomalyDetector(window_size=35, min_samples=12)
    sim = MotorTelemetrySimulator(seed=101)
    for _ in range(20):
        detector.evaluate(sim.next_reading())

    sim.set_fault("overheat")
    results = [detector.evaluate(sim.next_reading()) for _ in range(50)]
    assert results[-1].status == "CRITICAL"
    assert results[-1].channel_scores["temperature_c"].mean < 50.0
