# PulseIoT — Real-time AIoT Telemetry, Anomaly Detection & Self-Study Studio (Design Specification)

**Date:** 2026-12-08
**Project Path:** `C:\Users\Welcome to Windows11\.gemini\antigravity\scratch\pulse-iot`
**Target Timeline for Learner:** 2–5 ngày vừa chạy sản phẩm thật vừa tự học lại Python/AI từ gốc (45–60 phút/ngày).

---

## 1. Intent & The Why

Người học là sinh viên năm 2 Đại học Bách khoa Hà Nội (HUST), chuyên ngành **Embedded Systems & IoT**, định hướng **AI Engineering → EdgeAI → AIoT**. Người học từng học qua Python nhưng muốn bắt đầu lại từ trạng thái **coi như chưa biết gì (Zero-assumption)** để tự học ngay trong lúc làm dự án, đồng thời có ngay **một thành phẩm hoàn chỉnh, khác biệt, đẩy lên GitHub và có link/hình ảnh để "flex"** với bạn bè cũng như đưa vào CV thực tập.

Do đó, `PulseIoT` được thiết kế với **hai lớp gắn kết chặt chẽ**:
1. **Lớp Sản phẩm Thực chiến (`src/` + `web/`):** Một bảng điều khiển giám sát nút cảm biến động cơ ESP32 thời gian thực (Nhiệt độ, Độ rung RMS, Dòng điện, Điện áp), tự động phát hiện bất thường bằng thống kê trượt (**Rolling Z-Score + EWMA**), chẩn đoán nguyên nhân gốc bằng **Gemini 4 (`google-genai` Interactions API + Pydantic Structured Output)** kèm chế độ Fallback tất định khi chưa có API key, lưu lịch sử sự cố vào **SQLite**, và giao diện **Industrial Dark Bento Console** hỗ trợ **Chế độ Kép (Dual-Mode)**: nối trực tiếp Python FastAPI ở local hoặc tự chạy độc lập trên trình duyệt khi deploy tĩnh miễn phí lên Netlify/Cloudflare Pages.
2. **Lớp Tự học 4 Ngày từ Con số 0 (`learn/`):** Lộ trình học lại Python & AI gắn trực tiếp với chính mã nguồn của `PulseIoT`, kèm 4 bài Lab có giàn giáo giảm dần (**Fading Scaffolding** từ mức 4 xuống mức 1) và trình chấm bài + gợi ý từng bậc (**Progressive Hint Ladder**) `python learn/check_lab.py` để người học tự tay viết lại các lõi quan trọng mà không bị choáng ngợp hay phụ thuộc copy-paste.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Chạy ngay không rào cản (Zero-friction Run):** Clone repo, tạo `.venv`, cài 6 thư viện nhẹ, gõ 1 lệnh mở ngay giao diện Dashboard chạy sóng 20–50Hz mượt mà kể cả khi chưa điền `GEMINI_API_KEY` hay chưa cắm mạch ESP32 thật.
- **Đo lường kỹ thuật thật (Engineering Rigor):** Có script benchmark `scripts/run_eval_benchmark.py` chạy trên tập dữ liệu chuỗi thời gian có nhãn lỗi để xuất bảng số liệu thật (**Precision, Recall, F1-Score, Detection Latency p50/p95**) đưa vào `README.md`.
- **Dual-Mode Flexing:**
  - *Mode 1 (`LIVE PYTHON API`):* Khi chạy qua FastAPI (`uvicorn`), toàn bộ luồng Simulator, Z-Score Detector, SQLite History và Gemini AI chạy trên Python Backend.
  - *Mode 2 (`STANDALONE WEB DEMO`):* Khi deploy thư mục `web/` lên Netlify hoặc Cloudflare Pages (miễn phí \$0, cấu hình sẵn `netlify.toml`), giao diện tự nhận diện không có localhost backend và bật bộ mô phỏng vật lý + Z-Score + chẩn đoán mẫu ngay trên trình duyệt để bất kỳ ai bấm link trên GitHub/Facebook cũng tương tác được 100% nút bấm.
- **Tự học từ con số 0:** Mọi file Python trong `src/pulse_iot/` giữ dưới ~180 dòng, đặt tên rõ nghĩa, có docstring tiếng Việt giải thích `Input → Processing → Output`, kết hợp thư mục `learn/` gồm sổ tay 4 ngày + 4 bài tập thực hành có test chấm tự động.
- **Bộ nhận diện GitHub & Social Flex:** Có SVG Logo riêng, Hero Banner PNG gắn đầu `README.md`, Social Preview Card PNG, Knowledge Graph kiến trúc repo xuất từ `graphify` (`graphify-out/`), và 2 bản nháp bài đăng (Facebook/Threads & LinkedIn) biên tập tự nhiên qua `humanizer`.

### Non-Goals
- Không dùng React, Next.js, TypeScript bundler hay `node_modules` nặng nề cho giao diện web.
- Không dùng cơ sở dữ liệu rời (PostgreSQL/Redis/Docker) hay framework AI cồng kềnh (LangChain/CrewAI).
- Không bắt buộc phần cứng ESP32 vật lý (chỉ cung cấp module đọc JSON Serial tùy chọn `serial_bridge.py` để cắm mạch thật khi muốn nâng cấp).

### Anti-Goals (Những điều làm dự án thất bại dù code vẫn chạy)
- Viết code Python "ảo diệu" dùng comprehension lồng nhau phức tạp khiến người mới học lại đọc không hiểu.
- Hardcode hoặc làm lộ `GEMINI_API_KEY` ra phía trình duyệt.
- Bịa đặt con số Accuracy/Latency trong `README.md` mà không có script chạy kiểm chứng.
- Đưa sẵn toàn bộ lời giải ngay dưới câu hỏi trong bài tập `learn/labs/` khiến người học nhìn thấy đáp án trước khi tự suy nghĩ.

---

## 3. Constraints

- **Runtime:** Python >= 3.11 (máy người dùng đang chạy `Python 3.14.4` trên Windows 11, PowerShell 5.1).
- **Python Dependencies:** Chỉ dùng các thư viện chuẩn mực, gọn nhẹ: `fastapi`, `uvicorn`, `pydantic`, `google-genai>=3.5.0`, `pytest`, `httpx` (phục vụ `fastapi.testclient`), `python-dotenv`.
- **Gemini Model & SDK:** Bắt buộc dùng SDK `google-genai >= 3.5.0` với `client.interactions.create`, model mặc định `gemini-4-hydrogen` (cho phép cấu hình qua biến môi trường `GEMINI_MODEL`), và `response_format={"type": "text", "mime_type": "application/json", "schema": ...}`. Tuyệt đối không dùng các model cũ đã deprecated (`gemini-1.5-*`, `gemini-2.0-*`, `gemini-2.5-*`) hay `google-generativeai`.
- **Security:** Quản lý khóa qua `.env` (có `.env.example`), `.gitignore` chặn `.env`, `.venv/`, `*.db`, `__pycache__/`. Giới hạn độ dài đầu vào API và đặt timeout rõ ràng khi gọi LLM.
- **UI Accessibility & Visuals:** Tuân thủ Design System từ `ui-ux-pro-max` — dùng icon SVG sạch (không dùng emoji làm icon điều hướng cấu trúc), độ tương phản chữ >= 4.5:1 trên nền tối, hỗ trợ `prefers-reduced-motion`, responsive trên cả màn hình laptop và điện thoại (375px) khi bạn bè bấm link xem trên mobile.

---

## 4. Approaches Considered

1. **Cách A (Đã chọn): `Python FastAPI Backend + Clean Vanilla/CSS-Token Web Console (Dual-Mode: Live API & Static Browser Demo)`**
   - *Ưu điểm:* Người học nắm trọn kiến trúc Python Backend chuẩn công nghiệp (`FastAPI + Pydantic + SQLite + Pytest + Gemini SDK`), mã frontend không cần bước build Node.js, đồng thời thư mục `web/` có thể kéo-thả hoặc nối Git lên Netlify/Cloudflare Pages tạo link Live Demo vĩnh viễn \$0.
   - *Đánh đổi:* Cần một module mô phỏng nhỏ phía JS (`simulator_standalone.js`) song song với module Python để chế độ tĩnh hoạt động độc lập khi không có server Python.
2. **Cách B (Loại): `100% Python Streamlit / Gradio`**
   - *Lý do loại:* Giao diện đóng khung mẫu sẵn, khó tùy biến thẩm mỹ Bento Grid/HUD để "flex", không deploy thành trang tĩnh siêu nhanh trên Cloudflare/Netlify được.
3. **Cách C (Loại): `React/Next.js + FastAPI + Docker VPS`**
   - *Lý do loại:* Phình phạm vi sang hệ sinh thái Node/React build, vượt quá khung 2–5 ngày nhẹ nhàng cho người đang ôn lại Python từ đầu.

---

## 5. System Architecture & Data Contracts

### 5.1. Luồng dữ liệu chính (`Input → Processing → Output`)

```text
[ESP32 Simulator / USB Serial]
       │  (SensorReading: temp_c, vibration_g, current_a, voltage_v)
       ▼
[Rolling Anomaly Detector (Z-Score + EWMA)]
       │  (DetectionResult: status, max_z_score, triggered_channels, channel_scores)
       ├──► (Nếu WARNING/CRITICAL) ──► [SQLite Incident Store]
       │                                      │
       ▼                                      ▼
[FastAPI REST Endpoints] ◄─────────── [AI Diagnoser: Gemini 4 Hydrogen / Rule Fallback]
       │                              (DiagnosisReport JSON + latency_ms + token_cost)
       ▼
[Industrial Dark Bento Web Console (60fps Canvas + Fault Controls + Learning Inspector)]
```

### 5.2. Cấu trúc thư mục dự án

```text
pulse-iot/
├── .env.example
├── .gitignore
├── netlify.toml                         # Deploy tĩnh thư mục web/ 1-click lên Netlify
├── pyproject.toml                       # Cấu hình pytest & pythonpath
├── requirements.txt
├── README.md                            # Tài liệu Flagship Portfolio (humanized)
├── assets/
│   ├── logo.svg                         # Logo vector chính thức của PulseIoT
│   ├── banners/
│   │   ├── hero-banner.html             # Nguồn HTML/CSS xuất Hero Banner
│   │   ├── pulse-iot-hero-1280x640.png  # Ảnh Hero gắn đầu README GitHub
│   │   └── pulse-iot-social-1200x630.png# Ảnh Social Card đăng Facebook/LinkedIn
│   └── screenshots/
│       └── dashboard-live.png           # Ảnh chụp giao diện thật từ trình duyệt
├── design-system/
│   └── pulse-iot/
│       └── MASTER.md                    # Design System sinh từ ui-ux-pro-max
├── docs/
│   ├── FLEX_POSTS.md                    # Bài đăng mẫu Facebook/Bách Khoa & LinkedIn
│   └── superpowers/
│       ├── specs/2026-12-08-pulse-iot-design.md
│       └── plans/2026-12-08-pulse-iot.md
├── graphify-out/                        # Knowledge Graph kiến trúc codebase từ graphify
├── src/
│   └── pulse_iot/
│       ├── __init__.py
│       ├── models.py                    # Pydantic schemas (SensorReading, DetectionResult, DiagnosisReport)
│       ├── simulator.py                 # Mô phỏng vật lý ESP32 Motor Node & 4 chế độ bơm lỗi
│       ├── detector.py                  # Thuật toán cửa sổ trượt Z-Score + EWMA bắt bất thường
│       ├── ai_diagnoser.py              # Gọi Gemini 4 Interactions API + Fallback kỹ thuật tất định
│       ├── storage.py                   # Lưu & truy vấn lịch sử sự cố bằng SQLite3 chuẩn
│       ├── serial_bridge.py             # Đọc JSON từ cổng COM/USB ESP32 thật (tùy chọn)
│       └── app.py                       # Ứng dụng FastAPI phục vụ API + mount giao diện web/
├── web/
│   ├── index.html                       # Giao diện Industrial Dark Bento Console
│   ├── assets/logo.svg                  # Bản sao logo phục vụ deploy tĩnh độc lập thư mục web/
│   ├── styles/
│   │   ├── tokens.css                   # CSS Custom Properties từ Design System
│   │   └── app.css                      # Layout Bento Grid, responsive, reduced-motion
│   └── js/
│       ├── simulator_standalone.js      # Bộ giả lập + Z-Score phía trình duyệt cho Static Demo Mode
│       └── app.js                       # Vẽ sóng Canvas, gọi API / Fallback tĩnh, ngăn kéo AI & Tab Học tập
├── scripts/
│   └── run_eval_benchmark.py            # Đo Precision, Recall, F1, Latency p50/p95 trên 600 mẫu có nhãn
├── learn/
│   ├── START_HERE_4_DAY_ROADMAP.md      # Giáo trình tự học 4 ngày từ con số 0 gắn với từng file code
│   ├── check_lab.py                     # CLI chấm bài tự động + 3 tầng gợi ý Progressive Hint Ladder
│   └── labs/
│       ├── day1_python_sensor_basics.py # Ngày 1 (Scaffold Lv4): Biến, Dict, List, Hàm, Lọc biên cảm biến
│       ├── day2_zscore_detector.py      # Ngày 2 (Scaffold Lv3): Vòng lặp, Toán Mean/Std, Z-Score
│       ├── day3_pydantic_ai_schema.py   # Ngày 3 (Scaffold Lv2): Class, Pydantic Schema, Xử lý lỗi JSON AI
│       └── day4_fastapi_route.py        # Ngày 4 (Scaffold Lv1): Tự viết API kiểm tra sức khỏe thiết bị
└── tests/
    ├── test_simulator.py
    ├── test_detector.py
    ├── test_ai_diagnoser.py
    ├── test_api.py
    └── test_learning_labs.py
```

### 5.3. Hợp đồng API (`src/pulse_iot/app.py`)
- `GET /api/health` → Trả về trạng thái server, cấu hình Gemini (`gemini_configured: bool`, `model: str`), chế độ lỗi đang kích hoạt (`fault_mode`), số sự cố đã lưu.
- `GET /api/telemetry/tick` → Sinh 1 mẫu cảm biến mới từ Simulator, chạy qua `AnomalyDetector`, tự lưu vào SQLite nếu trạng thái chuyển sang `WARNING`/`CRITICAL` (có cooldown chống spam DB), trả về `{ reading, detection, system_stats }`.
- `POST /api/telemetry/analyze` → Nhận 1 gói `SensorReading` bất kỳ (từ người dùng, bài Lab hoặc ESP32 bên ngoài đẩy lên) và trả về `DetectionResult`.
- `POST /api/simulator/fault` → Đổi chế độ hoạt động (`normal`, `overheat`, `bearing_wear`, `voltage_sag`, `sensor_drift`) hoặc reset bộ đệm.
- `POST /api/diagnose` → Nhận snapshot đọc cảm biến + kết quả bất thường (hoặc lấy mẫu mới nhất), gọi `AIDiagnoser` trả về `DiagnosisReport` (`root_cause`, `severity`, `recommended_actions`, `confidence`, `physical_explanation`, `source_mode`, `latency_ms`, `estimated_cost_usd`).
- `GET /api/incidents?limit=20` → Lấy danh sách các sự cố gần nhất từ SQLite.
- `GET /` → Phục vụ trực tiếp giao diện `web/index.html` và tài nguyên tĩnh `web/`.

---

## 6. Builder Decisions Left Open (Reasonable Defaults)
- Chi tiết hệ số nhiễu Gaussian và hằng số quán tính nhiệt của động cơ trong `simulator.py` miễn sao trạng thái `normal` có Z-Score hầu hết < 2.2 và các chế độ lỗi vượt ngưỡng `WARNING` (Z >= 2.5) / `CRITICAL` (Z >= 3.2) rõ rệt, đạt F1 >= 0.88 trên script benchmark.
- Tinh chỉnh thẩm mỹ chi tiết của các thẻ Bento và hiệu ứng chuyển màu trên Canvas theo đúng bảng token do `ui-ux-pro-max` xuất ra.
