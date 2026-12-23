"""Bộ phát hiện bất thường thống kê trượt (RollingAnomalyDetector).

Phiên bản viết tường minh 100% bằng cú pháp Python nền tảng (`dict`, `list`, `for`, `if/else`)
để người mới học có thể đọc hiểu trọn vẹn từng dòng từ trên xuống dưới mà không vướng cú pháp viết tắt.
"""

from collections import deque
import math

from pulse_iot.models import ChannelScore, DetectionResult, SensorReading, SeverityLevel

# PHẦN 1: CÁC BẢNG CÀI ĐẶT CỐ ĐỊNH
# Danh sách 4 kênh cảm biến cần theo dõi trên động cơ
CHANNELS = ["temperature_c", "vibration_rms_g", "current_a", "voltage_v"]

# Tên tiếng Việt để hiển thị thông báo dễ đọc
CHANNEL_LABELS_VI = {
    "temperature_c": "Nhiệt độ (°C)",
    "vibration_rms_g": "Độ rung RMS (g)",
    "current_a": "Dòng điện (A)",
    "voltage_v": "Điện áp (V)",
}

# Độ dao động tối thiểu của mỗi kênh (giúp mẫu số không bao giờ bằng 0 khi chia)
MIN_STD_FLOOR = {
    "temperature_c": 0.65,
    "vibration_rms_g": 0.045,
    "current_a": 0.16,
    "voltage_v": 0.25,
}


# PHẦN 2: HÀM TÍNH TRUNG BÌNH (MEAN) VÀ ĐỘ LỆCH CHUẨN (STD)
def _compute_mean_and_std(values: deque, std_floor: float) -> tuple[float, float]:
    """Nhận vào 1 danh sách số gần nhất -> trả ra (trung_bình, độ_lệch_chuẩn)."""
    count = len(values)
    if count == 0:
        return 0.0, std_floor

    mean_val = sum(values) / count
    if count < 2:
        return mean_val, std_floor

    # Tính phương sai bằng vòng lặp for tường minh: trung bình của (x - mean)^2
    total_squared_diff = 0.0
    for x in values:
        diff = x - mean_val
        total_squared_diff = total_squared_diff + (diff * diff)

    variance = total_squared_diff / (count - 1)
    raw_std = math.sqrt(variance)

    # Nếu raw_std quá nhỏ (ví dụ bằng 0), lấy ngưỡng sàn std_floor thay thế
    if raw_std < std_floor:
        std_val = std_floor
    else:
        std_val = raw_std

    return mean_val, std_val


# PHẦN 3 & 4: BỘ DÒ BẤT THƯỜNG (CLASS LƯU LỊCH SỬ 40 MẪU GẦN NHẤT)
class RollingAnomalyDetector:
    """Theo dõi 4 kênh cảm biến theo thời gian thực và chấm điểm Z-Score."""

    def __init__(
        self,
        window_size: int = 40,
        min_samples: int = 12,
        warning_z: float = 2.6,
        critical_z: float = 3.4,
        ewma_alpha: float = 0.30,
    ) -> None:
        self.window_size = window_size
        self.min_samples = min_samples
        self.warning_z = warning_z
        self.critical_z = critical_z
        self.ewma_alpha = ewma_alpha

        # Tạo 4 "cuốn sổ trượt" (deque) cho 4 cảm biến; mỗi cuốn chỉ giữ tối đa 40 số mới nhất
        self._windows = {}
        self._ewma = {}
        for ch in CHANNELS:
            self._windows[ch] = deque(maxlen=window_size)
            self._ewma[ch] = None

    def reset(self) -> None:
        """Xóa sạch sổ lịch sử để học lại từ đầu."""
        for ch in CHANNELS:
            self._windows[ch].clear()
            self._ewma[ch] = None

    def _get_channel_value(self, reading: SensorReading, channel_name: str) -> float:
        """Lấy con số tương ứng của từng kênh từ gói tin SensorReading."""
        if channel_name == "temperature_c":
            return reading.temperature_c
        if channel_name == "vibration_rms_g":
            return reading.vibration_rms_g
        if channel_name == "current_a":
            return reading.current_a
        return reading.voltage_v

    def evaluate(self, reading: SensorReading) -> DetectionResult:
        """Chạy mỗi khi có 1 gói dữ liệu mới gửi về -> trả kết luận NORMAL / WARNING / CRITICAL."""
        # Bước A: Kiểm tra xem đã gom đủ 12 mẫu đầu tiên để làm nóng (warmup) chưa
        sample_count = len(self._windows["temperature_c"])
        is_warming_up = sample_count < self.min_samples

        channel_scores = {}
        triggered = []
        max_abs_z = 0.0

        # Bước B: Lần lượt kiểm tra từng kênh trong 4 kênh cảm biến
        for ch in CHANNELS:
            val = self._get_channel_value(reading, ch)
            window = self._windows[ch]

            # Tính giá trị làm mượt EWMA (trộn 30% số mới với 70% mức mượt cũ)
            prev_ewma = self._ewma[ch]
            if prev_ewma is None:
                ewma_val = val
            else:
                ewma_val = self.ewma_alpha * val + (1.0 - self.ewma_alpha) * prev_ewma
            self._ewma[ch] = ewma_val

            if is_warming_up:
                # Đang trong 12 mẫu đầu: chỉ ghi sổ để học mức bình thường, chưa báo lỗi
                window.append(val)
                mean_val, std_val = _compute_mean_and_std(window, MIN_STD_FLOOR[ch])
                z_val = 0.0
                anomalous = False
            else:
                # Đã đủ mẫu nền: tính Z-Score xem số mới lệch bao nhiêu lần so với sổ
                mean_val, std_val = _compute_mean_and_std(window, MIN_STD_FLOOR[ch])
                z_val = (val - mean_val) / std_val
                abs_z = abs(z_val)

                if abs_z >= self.warning_z:
                    anomalous = True
                    triggered.append(ch)
                else:
                    anomalous = False
                    # Chỉ ghi vào sổ nền khi mẫu này BÌNH THƯỜNG (chống trôi chuẩn khi lỗi kéo dài)
                    window.append(val)

                if abs_z > max_abs_z:
                    max_abs_z = abs_z

            channel_scores[ch] = ChannelScore(
                mean=round(mean_val, 3),
                std=round(std_val, 3),
                ewma=round(ewma_val, 3),
                z_score=round(z_val, 2),
                is_anomalous=anomalous,
            )

        # Bước C: Tổng kết trạng thái chung của cả động cơ từ độ lệch lớn nhất (max_abs_z)
        current_len = len(self._windows["temperature_c"])
        warmup_progress = round(min(1.0, current_len / self.min_samples), 2)

        status: SeverityLevel = "NORMAL"
        if not is_warming_up:
            if max_abs_z >= self.critical_z:
                status = "CRITICAL"
            elif max_abs_z >= self.warning_z:
                status = "WARNING"

        # Chấm điểm sức khỏe động cơ từ 100 xuống thấp dần nếu lệch mạnh
        if is_warming_up or max_abs_z <= 1.2:
            health_score = 100
        else:
            penalty = int((max_abs_z - 1.2) * 16.5)
            health_score = max(5, 100 - penalty)

        # Tạo câu kết luận tiếng Việt dễ hiểu
        if is_warming_up:
            summary_vi = f"Đang học ngưỡng nền chuẩn ({current_len}/{self.min_samples} mẫu)..."
        elif status == "NORMAL":
            summary_vi = f"Hệ thống ổn định — mọi kênh nằm trong dải nền (|Z| max = {max_abs_z:.2f})."
        else:
            label_list = []
            for ch in triggered:
                label_list.append(CHANNEL_LABELS_VI[ch])
            names = ", ".join(label_list)
            prefix = "CẢNH BÁO NGHIÊM TRỌNG" if status == "CRITICAL" else "Cảnh báo sớm"
            summary_vi = f"{prefix}: phát hiện lệch chuẩn trên [{names}] (|Z| max = {max_abs_z:.2f})."

        return DetectionResult(
            status=status,
            max_z_score=round(max_abs_z, 2),
            health_score=health_score,
            triggered_channels=triggered,
            channel_scores=channel_scores,
            warmup_progress=warmup_progress,
            summary_vi=summary_vi,
        )
