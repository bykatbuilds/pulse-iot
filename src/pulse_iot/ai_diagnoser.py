"""Dịch vụ Chẩn đoán Nguyên nhân gốc AIoT (Gemini 4 Hydrogen + Bộ Luật Vật lý dự phòng)."""

import os
import time
from typing import Any

from google import genai

from pulse_iot.models import (
    DetectionResult,
    DiagnosisLLMOutput,
    DiagnosisReport,
    SensorReading,
)

PLACEHOLDER_KEYS = {"", "your_api_key_here", "paste_your_key_here", "none", "null"}

SYSTEM_INSTRUCTION = (
    "Bạn là kỹ sư chẩn đoán thiết bị công nghiệp AIoT. Dựa trên 4 kênh cảm biến động cơ DC 24V "
    "và điểm Z-Score, hãy xác định nguyên nhân gốc rễ bằng tiếng Việt súc tích, thực tế. "
    "Phân biệt rõ quá nhiệt do kẹt tải (nhiệt độ tăng kèm dòng điện tăng) với lỗi trôi cảm biến nhiệt "
    "(nhiệt độ tăng nhưng dòng điện và độ rung vẫn bình thường)."
)


class AIDiagnoser:
    """Gọi Gemini 4 Structured Output nếu có API Key; tự động chuyển về Luật Vật lý nếu chưa có Key."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str | None = None,
        client: Any | None = None,
    ) -> None:
        raw_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self._api_key = raw_key.strip()
        self.model_name = (model_name or os.getenv("GEMINI_MODEL") or "gemini-4-hydrogen").strip()
        self._client = client

    def is_gemini_configured(self) -> bool:
        if self._client is not None:
            return True
        return self._api_key.lower() not in PLACEHOLDER_KEYS and len(self._api_key) >= 16

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def diagnose(self, reading: SensorReading, detection: DetectionResult) -> DiagnosisReport:
        t0 = time.perf_counter()
        if self.is_gemini_configured():
            try:
                return self._diagnose_with_gemini(reading, detection, t0)
            except Exception:
                pass
        return self._diagnose_with_physics_rules(reading, detection, t0)

    def _diagnose_with_gemini(
        self,
        reading: SensorReading,
        detection: DetectionResult,
        start_perf: float,
    ) -> DiagnosisReport:
        prompt = (
            f"Node: {reading.node_id} | Tick: {reading.tick}\n"
            f"- Nhiệt độ: {reading.temperature_c} °C (Z={detection.channel_scores['temperature_c'].z_score})\n"
            f"- Độ rung: {reading.vibration_rms_g} g (Z={detection.channel_scores['vibration_rms_g'].z_score})\n"
            f"- Dòng điện: {reading.current_a} A (Z={detection.channel_scores['current_a'].z_score})\n"
            f"- Điện áp: {reading.voltage_v} V (Z={detection.channel_scores['voltage_v'].z_score})\n"
            f"Trạng thái: {detection.status} | Kênh vượt ngưỡng: {detection.triggered_channels}"
        )

        interaction = self._get_client().interactions.create(
            model=self.model_name,
            system_instruction=SYSTEM_INSTRUCTION,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": DiagnosisLLMOutput.model_json_schema(),
            },
            timeout=15.0,
        )

        parsed = DiagnosisLLMOutput.model_validate_json(interaction.output_text)
        latency_ms = round((time.perf_counter() - start_perf) * 1000.0, 2)

        usage = getattr(interaction, "usage", None)
        in_tok = int(getattr(usage, "input_tokens", 0) or 280)
        out_tok = int(getattr(usage, "output_tokens", 0) or 120)
        est_cost = round((in_tok * 0.30 + out_tok * 1.20) / 1_000_000.0, 6)

        return DiagnosisReport(
            **parsed.model_dump(),
            source_mode="gemini_live",
            model_name=self.model_name,
            latency_ms=latency_ms,
            estimated_cost_usd=max(est_cost, 0.000001),
        )

    def _diagnose_with_physics_rules(
        self,
        reading: SensorReading,
        detection: DetectionResult,
        start_perf: float,
    ) -> DiagnosisReport:
        # Áp dụng trực tiếp logic Luật Vật lý từ Bước 4.1
        if reading.voltage_v < 20.0:
            cause = "Sụt áp nguồn cấp DC 24V (Power Supply Voltage Sag)"
            explanation = (
                f"Điện áp tụt xuống {reading.voltage_v}V (< 20.0V), làm dòng điện tăng bù để giữ tải."
            )
            actions = [
                "Kiểm tra bộ nguồn tổ ong 24V DC và tiếp xúc cầu đấu dây.",
                "Đo tải các thiết bị dùng chung đường nguồn 24V.",
            ]
            conf = 0.92
        elif reading.vibration_rms_g > 0.75:
            cause = "Mòn vòng bi bạc đạn hoặc lệch trục (Bearing Wear)"
            explanation = (
                f"Độ rung RMS vọt lên {reading.vibration_rms_g}g trong khi nguồn áp vẫn ổn định {reading.voltage_v}V."
            )
            actions = [
                "Giảm tốc động cơ, kiểm tra ốc chân đế và khe hở vòng bi.",
                "Bổ sung mỡ bôi trơn hoặc thay bạc đạn trước khi kẹt cứng trục.",
            ]
            conf = 0.91
        elif reading.temperature_c > 60.0 and reading.current_a > 3.5:
            cause = "Quá nhiệt thật do kẹt tải cơ khí (Thermal Overload)"
            explanation = (
                f"Nhiệt độ tăng cao ({reading.temperature_c}°C) VÀ dòng điện vọt lên {reading.current_a}A (> 3.5A), "
                f"chứng tỏ động cơ đang gồng tải tỏa nhiệt thật."
            )
            actions = [
                "Kiểm tra ngay trục truyền động xem có bị kẹt tải hoặc ma sát lớn không.",
                "Làm sạch quạt/khe tản nhiệt và hạ tải cho tới khi nhiệt độ dưới 50°C.",
            ]
            conf = 0.94
        elif reading.temperature_c > 60.0 and reading.current_a <= 3.5:
            cause = "Trôi chuẩn cảm biến nhiệt độ (Sensor Calibration Drift)"
            explanation = (
                f"Nhiệt độ báo {reading.temperature_c}°C nhưng dòng điện vẫn thấp bình thường ({reading.current_a}A <= 3.5A) "
                f"và độ rung êm ({reading.vibration_rms_g}g) — dấu hiệu cảm biến nhiệt báo sai."
            )
            actions = [
                "Dùng súng đo nhiệt hồng ngoại kiểm tra lại vỏ động cơ thực tế.",
                "Kiểm tra dây tín hiệu đầu dò nhiệt và hiệu chuẩn lại offset ADC trên ESP32.",
            ]
            conf = 0.89
        else:
            cause = "Động cơ vận hành ổn định trong dải chuẩn"
            explanation = (
                f"Nhiệt độ ({reading.temperature_c}°C), độ rung ({reading.vibration_rms_g}g), "
                f"dòng ({reading.current_a}A) và áp ({reading.voltage_v}V) đều ở mức khỏe mạnh."
            )
            actions = [
                "Tiếp tục duy trì chế độ giám sát tự động.",
                "Không cần can thiệp bảo trì.",
            ]
            conf = 0.96

        latency_ms = round((time.perf_counter() - start_perf) * 1000.0, 2)
        return DiagnosisReport(
            root_cause=cause,
            severity=detection.status,
            confidence=conf,
            physical_explanation=explanation,
            recommended_actions=actions,
            source_mode="rule_fallback",
            model_name="physics-rule-engine-v1",
            latency_ms=latency_ms,
            estimated_cost_usd=0.0,
        )
