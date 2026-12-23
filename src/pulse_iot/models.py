"""Hợp đồng dữ liệu cảm biến, kết quả phát hiện bất thường và báo cáo AI cho PulseIoT."""

from typing import Literal
from pydantic import BaseModel, Field

FaultMode = Literal["normal", "overheat", "bearing_wear", "voltage_sag", "sensor_drift"]
SeverityLevel = Literal["NORMAL", "WARNING", "CRITICAL"]


class SensorReading(BaseModel):
    """Một gói dữ liệu đo từ động cơ ESP32 tại một thời điểm (tick)."""

    node_id: str = Field(default="ESP32-MOTOR-01", min_length=1, max_length=64)
    timestamp_ms: int = Field(ge=0)
    tick: int = Field(ge=1)
    fault_mode: FaultMode = Field(default="normal")
    temperature_c: float = Field(ge=-40.0, le=200.0)
    vibration_rms_g: float = Field(ge=0.0, le=25.0)
    current_a: float = Field(ge=0.0, le=50.0)
    voltage_v: float = Field(ge=0.0, le=60.0)


class ChannelScore(BaseModel):
    """Chỉ số thống kê trượt cho từng kênh cảm biến riêng lẻ."""

    mean: float
    std: float
    ewma: float
    z_score: float
    is_anomalous: bool


class DetectionResult(BaseModel):
    """Kết quả đánh giá bất thường tổng hợp trên cả 4 kênh cảm biến."""

    status: SeverityLevel
    max_z_score: float = Field(ge=0.0)
    health_score: int = Field(ge=0, le=100)
    triggered_channels: list[str] = Field(default_factory=list)
    channel_scores: dict[str, ChannelScore]
    warmup_progress: float = Field(ge=0.0, le=1.0)
    summary_vi: str


class DiagnosisLLMOutput(BaseModel):
    """Khuôn JSON bắt buộc khi Gemini 4 trả kết quả chẩn đoán về."""

    root_cause: str
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)
    physical_explanation: str
    recommended_actions: list[str] = Field(min_length=2, max_length=5)


class DiagnosisReport(DiagnosisLLMOutput):
    """Báo cáo chẩn đoán đầy đủ gửi lên Web Console (kèm độ trễ ms & chi phí token)."""

    source_mode: Literal["gemini_live", "rule_fallback"]
    model_name: str
    latency_ms: float = Field(ge=0.0)
    estimated_cost_usd: float = Field(ge=0.0)


class FaultSwitchRequest(BaseModel):
    """Yêu cầu đổi kịch bản lỗi trên bộ giả lập."""

    fault_mode: FaultMode
    reset_baseline: bool = False


class DiagnoseRequest(BaseModel):
    """Yêu cầu chẩn đoán lỗi (nếu để trống sẽ tự lấy mẫu cảm biến mới nhất)."""

    reading: SensorReading | None = None
    detection: DetectionResult | None = None
