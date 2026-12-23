# PulseIoT

**PulseIoT** là bảng điều khiển giám sát 4 kênh cảm biến động cơ công nghiệp (Nhiệt độ, Độ rung RMS, Dòng điện, Điện áp) theo thời gian thực, kết hợp phát hiện bất thường bằng thống kê trượt **Gated Rolling Z-Score + EWMA** và chẩn đoán nguyên nhân gốc bằng **Gemini 4 (`google-genai` Interactions API)**.

Dự án chạy ở **2 chế độ (Dual-Mode)**:
- **Live Python API (Local):** Đọc dữ liệu từ bộ giả lập động cơ (`simulator.py`) hoặc cổng USB Serial mạch ESP32 (`serial_bridge.py`), phân tích qua FastAPI, lưu lịch sử sự cố vào SQLite và gọi Gemini 4 trả về báo cáo chuẩn JSON (`DiagnosisReport`). Khi chưa cấu hình `GEMINI_API_KEY`, hệ thống tự chuyển sang bộ Luật Vật lý dự phòng để vẫn chạy bình thường.
- **Static Web Demo (Public \$0):** Thư mục `web/` tự nhận diện khi không có server Python và bật bộ mô phỏng vật lý + Z-Score ngay trên trình duyệt. Chỉ cần đẩy lên Netlify (`netlify.toml` có sẵn) hoặc Cloudflare Pages là có link gửi bạn bè tương tác trực tiếp.

---

## Số liệu kiểm chứng thực tế

Chạy tái lập trên máy local (Python 3.14, Windows 11) bằng `scripts/run_eval_benchmark.py` (600 chu kỳ có nhãn lỗi, `seed=42`, bỏ qua 12 mẫu làm nóng bộ đệm):

| Chỉ số | Kết quả đo thật |
| :--- | :--- |
| Mẫu đánh giá | `588` (`TP=200`, `FP=5`, `FN=0`, `TN=383`) |
| Precision | `97.56%` |
| Recall | `100.00%` |
| F1-Score | `98.77%` |
| Latency (p50 / p95) | `0.0552 ms` / `0.1126 ms` |
| Kiểm thử tự động (`pytest`) | `13 passed` |

---

## Kiến trúc & Cấu trúc mã nguồn

```text
[ESP32 Serial / Motor Simulator]
       │  (SensorReading: temp_c, vibration_rms_g, current_a, voltage_v)
       ▼
[Pydantic Validation Gate — models.py]
       │
       ▼
[Gated Rolling Z-Score + EWMA — detector.py]
       ├──► (WARNING / CRITICAL) ──► [SQLite IncidentStore — storage.py]
       └──► [Gemini 4 Hydrogen / Physics Rule Fallback — ai_diagnoser.py]
       │
       ▼
[FastAPI REST API — app.py] ◄──► [Industrial Dark Bento Console — web/]
```

```text
pulse-iot/
├── src/pulse_iot/
│   ├── models.py          # Pydantic schemas & giới hạn vật lý 4 cảm biến
│   ├── simulator.py       # Giả lập quán tính nhiệt + 4 kịch bản lỗi
│   ├── serial_bridge.py   # Parse dòng JSON từ ESP32 qua USB Serial
│   ├── detector.py        # Rolling Z-Score + EWMA có khóa nền
│   ├── ai_diagnoser.py    # Gemini 4 Structured Output + Luật Vật lý dự phòng
│   ├── storage.py         # Lưu nhật ký sự cố SQLite chống ghi trùng
│   └── app.py             # FastAPI backend & phục vụ giao diện web/
├── web/                   # Dual-Mode Industrial Dark Bento Console
├── scripts/
│   └── run_eval_benchmark.py
├── tests/                 # Unit & integration tests (pytest)
├── design-system/         # Design tokens sinh bằng ui-ux-pro-max
├── assets/                # Logo SVG & mẫu Hero Banner HTML
└── netlify.toml           # Cấu hình deploy bản Static Demo miễn phí
```

---

## Cách chạy trên máy (3 lệnh)

```powershell
# 1. Tạo môi trường ảo và cài thư viện
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Chạy kiểm thử và đo benchmark
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe scripts/run_eval_benchmark.py

# 3. Khởi chạy server & mở trình duyệt tại http://127.0.0.1:8000
.\.venv\Scripts\python.exe -m uvicorn pulse_iot.app:app --app-dir src --reload --port 8000
```

Tài liệu API tương tác tự động có tại `http://127.0.0.1:8000/docs`.

*(Tùy chọn)* Tạo file `.env` từ `.env.example` và điền `GEMINI_API_KEY` để bật chế độ chẩn đoán trực tiếp bằng `gemini-4-hydrogen`. Nếu để trống, ứng dụng vẫn chạy đầy đủ tính năng bằng `physics-rule-engine-v1`.

---

## Điểm kỹ thuật đáng chú ý

- **Chống trôi chuẩn (Baseline Gating):** Trong `detector.py`, các mẫu bị đánh dấu bất thường không được nạp vào cửa sổ nền `deque(maxlen=40)`, nên lỗi kéo dài không làm đường trung bình trượt theo và làm mất cảnh báo.
- **Chống chia cho 0 (`MIN_STD_FLOOR`):** Khi tín hiệu đứng yên phẳng tuyệt đối (`std = 0`), thuật toán kẹp ngưỡng sàn theo đặc tính vật lý từng kênh để tránh lỗi `ZeroDivisionError`.
- **Phân biệt quá nhiệt thật với lỗi cảm biến:** Cả hai trường hợp đều đẩy nhiệt độ lên cao, nhưng kịch bản `overheat` kéo dòng điện tăng theo tải (`I > 3.5A`), còn `sensor_drift` giữ nguyên dòng và rung ở mức nền.
- **An toàn API & dữ liệu:** Khóa bí mật nằm hoàn toàn trong `.env` (đã chặn bởi `.gitignore`), truy vấn SQLite dùng tham số `?` để tránh SQL Injection, và log sự cố được chống ghi trùng theo đợt lỗi.
