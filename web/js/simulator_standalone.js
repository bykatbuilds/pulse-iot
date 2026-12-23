/**
 * Bộ mô phỏng vật lý + Gated Rolling Z-Score độc lập trên trình duyệt (Static Demo Mode).
 * Dùng khi triển khai thư mục `web/` lên Netlify / Cloudflare Pages mà không cần server Python.
 */

const BASE = { temp: 44.5, vib: 0.18, curr: 2.35, volt: 24.0 };
const STD_FLOOR = { temperature_c: 0.65, vibration_rms_g: 0.045, current_a: 0.16, voltage_v: 0.25 };
const CHANNELS = ["temperature_c", "vibration_rms_g", "current_a", "voltage_v"];
const LABELS_VI = {
  temperature_c: "Nhiệt độ (°C)",
  vibration_rms_g: "Độ rung RMS (g)",
  current_a: "Dòng điện (A)",
  voltage_v: "Điện áp (V)",
};

function gauss(std = 1) {
  const u = Math.max(1e-7, Math.random());
  const v = Math.random();
  return Math.sqrt(-2.0 * Math.log(u)) * Math.cos(2.0 * Math.PI * v) * std;
}

function round(num, digits = 2) {
  const f = 10 ** digits;
  return Math.round(num * f) / f;
}

export class StandaloneEngine {
  constructor() {
    this.nodeId = "ESP32-MOTOR-01";
    this.reset();
  }

  reset() {
    this.tickNum = 0;
    this.faultMode = "normal";
    this.tempC = BASE.temp;
    this.driftC = 0;
    this.windows = { temperature_c: [], vibration_rms_g: [], current_a: [], voltage_v: [] };
    this.ewma = { temperature_c: null, vibration_rms_g: null, current_a: null, voltage_v: null };
    this.incidents = [];
    this.activeEpisode = null;
    this.lastPayload = null;
  }

  setFault(mode, resetBaseline = false) {
    if (resetBaseline) {
      this.reset();
      return;
    }
    if (mode !== "sensor_drift") this.driftC = 0;
    this.faultMode = mode;
    if (mode === "normal") this.activeEpisode = null;
  }

  tick() {
    this.tickNum += 1;
    let targetTemp = BASE.temp;
    let vib = BASE.vib + gauss(0.02);
    let curr = BASE.curr + gauss(0.07);
    let volt = BASE.volt + gauss(0.11);

    if (this.faultMode === "overheat") {
      targetTemp = 82.0;
      curr += 1.75;
    } else if (this.faultMode === "bearing_wear") {
      vib = 1.15 + gauss(0.10);
    } else if (this.faultMode === "voltage_sag") {
      volt = 18.8 + gauss(0.20);
    } else if (this.faultMode === "sensor_drift") {
      this.driftC = Math.min(28.0, this.driftC + 0.85);
    }

    this.tempC = this.tempC + 0.2 * (targetTemp - this.tempC) + gauss(0.25);

    const reading = {
      node_id: this.nodeId,
      timestamp_ms: Date.now(),
      tick: this.tickNum,
      fault_mode: this.faultMode,
      temperature_c: round(this.tempC + this.driftC, 2),
      vibration_rms_g: round(Math.max(0.02, vib), 3),
      current_a: round(Math.max(0.1, curr), 2),
      voltage_v: round(Math.max(5.0, volt), 2),
    };

    const detection = this.evaluate(reading);
    if (detection.status !== "NORMAL" && this.faultMode !== "normal") {
      const key = `${this.nodeId}:${this.faultMode}`;
      if (this.activeEpisode !== key) {
        this.activeEpisode = key;
        this.incidents.unshift({
          id: this.incidents.length + 1,
          timestamp_ms: reading.timestamp_ms,
          tick: reading.tick,
          node_id: reading.node_id,
          fault_mode: reading.fault_mode,
          severity: detection.status,
          max_z_score: detection.max_z_score,
          triggered_channels: detection.triggered_channels,
          temperature_c: reading.temperature_c,
          vibration_rms_g: reading.vibration_rms_g,
          current_a: reading.current_a,
          voltage_v: reading.voltage_v,
          summary_vi: detection.summary_vi,
        });
        if (this.incidents.length > 30) this.incidents.pop();
      }
    } else if (detection.status === "NORMAL") {
      this.activeEpisode = null;
    }

    this.lastPayload = { reading, detection };
    return { reading, detection, incident_count: this.incidents.length };
  }

  evaluate(reading) {
    const minSamples = 12;
    const windowSize = 40;
    const warningZ = 2.6;
    const criticalZ = 3.4;
    const warming = this.windows.temperature_c.length < minSamples;
    const channelScores = {};
    const triggered = [];
    let maxZ = 0;

    for (const ch of CHANNELS) {
      const val = reading[ch];
      const w = this.windows[ch];
      const prevEwma = this.ewma[ch];
      const ewmaVal = prevEwma === null ? val : 0.3 * val + 0.7 * prevEwma;
      this.ewma[ch] = ewmaVal;

      let mean = val;
      let std = STD_FLOOR[ch];
      if (w.length > 0) {
        mean = w.reduce((a, b) => a + b, 0) / w.length;
        if (w.length >= 2) {
          const variance = w.reduce((acc, x) => acc + (x - mean) ** 2, 0) / (w.length - 1);
          std = Math.max(Math.sqrt(variance), STD_FLOOR[ch]);
        }
      }

      let z = 0;
      let anomalous = false;
      if (warming) {
        w.push(val);
        if (w.length > windowSize) w.shift();
      } else {
        z = (val - mean) / std;
        const absZ = Math.abs(z);
        anomalous = absZ >= warningZ;
        if (anomalous) {
          triggered.push(ch);
        } else {
          w.push(val);
          if (w.length > windowSize) w.shift();
        }
        if (absZ > maxZ) maxZ = absZ;
      }

      channelScores[ch] = {
        mean: round(mean, 3),
        std: round(std, 3),
        ewma: round(ewmaVal, 3),
        z_score: round(z, 2),
        is_anomalous: anomalous,
      };
    }

    let status = "NORMAL";
    if (!warming) {
      if (maxZ >= criticalZ) status = "CRITICAL";
      else if (maxZ >= warningZ) status = "WARNING";
    }
    const health = warming || maxZ <= 1.2 ? 100 : Math.max(5, Math.min(100, Math.round(100 - (maxZ - 1.2) * 16.5)));
    const summary_vi = warming
      ? `Đang học ngưỡng nền chuẩn (${this.windows.temperature_c.length}/${minSamples} mẫu)...`
      : status === "NORMAL"
      ? `Hệ thống ổn định — mọi kênh nằm trong dải nền (|Z| max = ${round(maxZ, 2)}).`
      : `${status === "CRITICAL" ? "CẢNH BÁO NGHIÊM TRỌNG" : "Cảnh báo sớm"}: phát hiện lệch chuẩn trên [${triggered
          .map((c) => LABELS_VI[c])
          .join(", ")}] (|Z| max = ${round(maxZ, 2)}).`;

    return {
      status,
      max_z_score: round(maxZ, 2),
      health_score: health,
      triggered_channels: triggered,
      channel_scores: channelScores,
      warmup_progress: round(Math.min(1, this.windows.temperature_c.length / minSamples), 2),
      summary_vi,
    };
  }

  diagnose() {
    const t0 = performance.now();
    const { reading, detection } = this.lastPayload || this.tick();
    let root_cause = "Động cơ vận hành ổn định trong dải chuẩn";
    let physical_explanation = `Nhiệt độ (${reading.temperature_c}°C), độ rung (${reading.vibration_rms_g}g), dòng (${reading.current_a}A) và áp (${reading.voltage_v}V) đều ở mức khỏe mạnh.`;
    let recommended_actions = ["Tiếp tục giám sát tự động.", "Không cần can thiệp bảo trì."];
    let confidence = 0.96;

    if (reading.voltage_v < 20.0) {
      root_cause = "Sụt áp nguồn cấp DC 24V (Power Supply Voltage Sag)";
      physical_explanation = `Điện áp tụt xuống ${reading.voltage_v}V (< 20.0V), kéo dòng tăng bù để duy trì tải.`;
      recommended_actions = [
        "Kiểm tra bộ nguồn tổ ong 24V DC và tiếp xúc cầu đấu dây.",
        "Đo tải các thiết bị dùng chung đường nguồn 24V.",
      ];
      confidence = 0.92;
    } else if (reading.vibration_rms_g > 0.75) {
      root_cause = "Mòn vòng bi bạc đạn hoặc lệch trục (Bearing Wear)";
      physical_explanation = `Độ rung RMS vọt lên ${reading.vibration_rms_g}g trong khi nguồn áp giữ ổn định ${reading.voltage_v}V.`;
      recommended_actions = [
        "Giảm tốc động cơ, kiểm tra ốc chân đế và khe hở vòng bi.",
        "Bổ sung mỡ bôi trơn hoặc thay bạc đạn trước khi kẹt cứng.",
      ];
      confidence = 0.91;
    } else if (reading.temperature_c > 60.0 && reading.current_a > 3.5) {
      root_cause = "Quá nhiệt thật do kẹt tải cơ khí (Thermal Overload)";
      physical_explanation = `Nhiệt độ cao (${reading.temperature_c}°C) VÀ dòng điện vọt lên ${reading.current_a}A (> 3.5A) — tỏa nhiệt thật do tải nặng.`;
      recommended_actions = [
        "Kiểm tra cơ cấu truyền động xem có kẹt tải hay ma sát lớn không.",
        "Làm sạch quạt/khe tản nhiệt và hạ tải xuống dưới 50°C.",
      ];
      confidence = 0.94;
    } else if (reading.temperature_c > 60.0 && reading.current_a <= 3.5) {
      root_cause = "Trôi chuẩn cảm biến nhiệt độ (Sensor Calibration Drift)";
      physical_explanation = `Nhiệt độ báo ${reading.temperature_c}°C nhưng dòng điện vẫn thấp bình thường (${reading.current_a}A <= 3.5A) — cảm biến báo sai.`;
      recommended_actions = [
        "Dùng súng đo nhiệt hồng ngoại kiểm tra lại vỏ động cơ thực tế.",
        "Kiểm tra dây tín hiệu đầu dò nhiệt và hiệu chuẩn lại offset ADC.",
      ];
      confidence = 0.89;
    }

    return {
      root_cause,
      severity: detection.status,
      confidence,
      physical_explanation,
      recommended_actions,
      source_mode: "rule_fallback",
      model_name: "browser-physics-engine-v1",
      latency_ms: round(Math.max(0.05, performance.now() - t0), 2),
      estimated_cost_usd: 0.0,
    };
  }
}
