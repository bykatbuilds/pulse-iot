# Mẫu bài đăng giới thiệu dự án PulseIoT

## 1. Bản ngắn (Facebook / Nhóm sinh viên Bách Khoa)

Mình vừa làm xong mini-project đầu tay hướng AIoT tên là **PulseIoT** — bảng điều khiển giám sát 4 cảm biến động cơ (nhiệt độ, độ rung, dòng điện, điện áp), tự bắt bất thường bằng Rolling Z-Score và gọi Gemini 4 chẩn đoán nguyên nhân gốc.

Thay vì chỉ làm chatbot hay tóm tắt PDF, mình chọn bài toán gần với ngành Embedded/IoT đang học ở HUST. Điểm vui nhất là tách được lỗi **quá nhiệt thật do kẹt tải** (nhiệt + dòng cùng tăng) với **cảm biến nhiệt báo sai** (nhiệt tăng nhưng dòng và rung vẫn êm).

Số liệu tự đo trên 600 mẫu giả lập (`seed=42`): F1-Score `98.77%`, độ trễ phát hiện p95 `0.11 ms`, kèm 13 bài test `pytest` chạy xanh. Code và hướng dẫn chạy mình để ở đây, có sẵn bản Static Demo chạy thẳng trên trình duyệt:
- GitHub: https://github.com/bykatbuilds/pulse-iot
- Demo: https://pulse-iot.netlify.app/

Anh em vào bấm thử mấy nút bơm lỗi rồi góp ý giúp mình cải thiện thêm nhé (bước sau mình định cắm mạch ESP32 thật đọc qua Serial).

---

## 2. Bản chuyên nghiệp (LinkedIn)

Just wrapped up **PulseIoT**, a real-time AIoT motor telemetry and anomaly diagnosis console built with **Python, FastAPI, SQLite, Pydantic, and Gemini 4 (`google-genai` Interactions API)**.

**What it does:**
- Streams 4 sensor channels (temperature, RMS vibration, current, voltage) from a physics-based ESP32 motor simulator or a USB Serial JSON bridge (`serial_bridge.py`).
- Detects anomalies using a **gated rolling Z-score + EWMA** detector that prevents sustained faults from contaminating the healthy baseline window.
- Separates genuine **thermal overload** (temperature + current rise together) from **sensor calibration drift** (temperature drifts while current and vibration remain normal).
- Generates structured JSON root-cause reports via Gemini 4 with an automatic physics-rule fallback when no API key is set.
- Ships in **Dual-Mode**: FastAPI backend locally, or a standalone browser simulator (`web/`) for zero-cost static hosting on Netlify/Cloudflare Pages.

**Measured benchmark (600 labeled ticks, seed=42):**
- Precision: `97.56%` | Recall: `100.00%` | F1-Score: `98.77%`
- Detection latency: `0.055 ms` (p50) / `0.113 ms` (p95)
- Automated suite: `13/13 pytest` passing

Repo: https://github.com/bykatbuilds/pulse-iot | Live demo: https://pulse-iot.netlify.app/

Feedback is welcome. Next step is streaming live packets from a physical ESP32 + MPU6050/DS18B20 rig.
