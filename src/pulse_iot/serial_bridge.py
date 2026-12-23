"""Cầu nối đọc dữ liệu JSON từ mạch ESP32 thật qua cổng USB Serial."""

import json
from pulse_iot.models import SensorReading


def parse_serial_json_line(raw_line: str, tick: int = 1) -> SensorReading | None:
    """Chuyển 1 dòng chuỗi từ cổng Serial thành `SensorReading` an toàn, bỏ qua dòng nhiễu."""
    try:
        data = json.loads(raw_line)
        return SensorReading(
            timestamp_ms=1000,
            tick=tick,
            temperature_c=data["temp"],
            vibration_rms_g=data["vib"],
            current_a=data["curr"],
            voltage_v=data["volt"],
        )
    except Exception:
        return None
