"""Kiểm thử tự động cho bộ giả lập động cơ ESP32 (MotorTelemetrySimulator)."""

from pulse_iot.simulator import MotorTelemetrySimulator


def test_normal_mode_stays_within_healthy_bounds() -> None:
    sim = MotorTelemetrySimulator(node_id="ESP32-TEST", seed=42)
    for _ in range(25):
        reading = sim.next_reading()
        assert 38.0 <= reading.temperature_c <= 52.0
        assert 0.05 <= reading.vibration_rms_g <= 0.40
        assert 22.8 <= reading.voltage_v <= 24.8


def test_overheat_increases_temperature_and_current() -> None:
    sim = MotorTelemetrySimulator(seed=7)
    sim.set_fault("overheat")
    for _ in range(18):
        reading = sim.next_reading()

    assert reading.temperature_c > 68.0
    assert reading.current_a > 3.6


def test_bearing_wear_spikes_vibration() -> None:
    sim = MotorTelemetrySimulator(seed=11)
    sim.set_fault("bearing_wear")
    reading = sim.next_reading()
    assert reading.vibration_rms_g > 0.85


def test_voltage_sag_drops_voltage() -> None:
    sim = MotorTelemetrySimulator(seed=19)
    sim.set_fault("voltage_sag")
    reading = sim.next_reading()
    assert reading.voltage_v < 20.5
