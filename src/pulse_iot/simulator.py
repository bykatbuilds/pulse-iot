"""Bộ giả lập vật lý nút cảm biến động cơ công nghiệp ESP32."""

import random
import time

from pulse_iot.models import FaultMode, SensorReading


class MotorTelemetrySimulator:
    """Mô phỏng chuỗi thời gian 4 kênh cảm biến động cơ gắn ESP32."""

    def __init__(self, node_id: str = "ESP32-MOTOR-01", seed: int | None = None) -> None:
        self.node_id = node_id
        self._seed = seed
        self._rng = random.Random(seed)
        self.fault_mode: FaultMode = "normal"
        self.tick: int = 0
        self._temp_c: float = 44.5
        self._drift_c: float = 0.0

    def set_fault(self, mode: FaultMode) -> None:
        if mode != "sensor_drift":
            self._drift_c = 0.0
        self.fault_mode = mode

    def reset(self) -> None:
        if self._seed is not None:
            self._rng = random.Random(self._seed)
        self.fault_mode = "normal"
        self.tick = 0
        self._temp_c = 44.5
        self._drift_c = 0.0

    def next_reading(self) -> SensorReading:
        self.tick += 1
        target_temp = 44.5
        vib = 0.18 + self._rng.gauss(0.0, 0.02)
        current = 2.35 + self._rng.gauss(0.0, 0.07)
        voltage = 24.0 + self._rng.gauss(0.0, 0.11)

        if self.fault_mode == "overheat":
            target_temp = 82.0
            current = current + 1.75
        elif self.fault_mode == "bearing_wear":
            vib = 1.15 + self._rng.gauss(0.0, 0.10)
        elif self.fault_mode == "voltage_sag":
            voltage = 18.8 + self._rng.gauss(0.0, 0.20)
        elif self.fault_mode == "sensor_drift":
            # Chỉ có cảm biến nhiệt bị cộng dồn sai số, còn dòng điện và độ rung vẫn bình thường
            self._drift_c = min(28.0, self._drift_c + 0.85)

        self._temp_c = self._temp_c + 0.2 * (target_temp - self._temp_c) + self._rng.gauss(0.0, 0.25)

        return SensorReading(
            node_id=self.node_id,
            timestamp_ms=int(time.time() * 1000),
            tick=self.tick,
            fault_mode=self.fault_mode,
            temperature_c=round(self._temp_c + self._drift_c, 2),
            vibration_rms_g=round(max(0.02, vib), 3),
            current_a=round(max(0.1, current), 2),
            voltage_v=round(max(5.0, voltage), 2),
        )
