/**
 * Standalone browser physics + gated rolling Z-score engine (Static Demo Mode).
 * Runs automatically on Netlify / Cloudflare Pages when no local Python API is reachable.
 */

const BASE = { temp: 44.5, vib: 0.18, curr: 2.35, volt: 24.0 };
const STD_FLOOR = { temperature_c: 0.65, vibration_rms_g: 0.045, current_a: 0.16, voltage_v: 0.25 };
const CHANNELS = ["temperature_c", "vibration_rms_g", "current_a", "voltage_v"];
const LABELS = {
  temperature_c: "Temperature",
  vibration_rms_g: "Vibration",
  current_a: "Current",
  voltage_v: "Voltage",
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
      ? `Learning healthy baseline (${this.windows.temperature_c.length}/${minSamples} samples)...`
      : status === "NORMAL"
      ? `All channels normal (|Z| max = ${round(maxZ, 2)}).`
      : `${status === "CRITICAL" ? "CRITICAL" : "WARNING"}: spike on [${triggered
          .map((c) => LABELS[c])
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
    let root_cause = "Motor is running normally";
    let physical_explanation = `Temp (${reading.temperature_c}°C), vibration (${reading.vibration_rms_g}g), current (${reading.current_a}A), and voltage (${reading.voltage_v}V) are all within baseline.`;
    let recommended_actions = ["Keep monitoring on the normal schedule.", "No maintenance needed right now."];
    let confidence = 0.96;

    if (reading.voltage_v < 20.0) {
      root_cause = "24V Power Supply Voltage Sag";
      physical_explanation = `Supply voltage dropped to ${reading.voltage_v}V (< 20.0V), forcing current higher to hold load.`;
      recommended_actions = [
        "Check the 24V DC power supply and wire terminals.",
        "Measure shared loads on the same 24V rail.",
      ];
      confidence = 0.92;
    } else if (reading.vibration_rms_g > 0.75) {
      root_cause = "Bearing Wear or Shaft Misalignment (mòn vòng bi)";
      physical_explanation = `RMS vibration jumped to ${reading.vibration_rms_g}g while supply voltage stayed steady at ${reading.voltage_v}V.`;
      recommended_actions = [
        "Reduce motor load and inspect bearing play and mounting bolts.",
        "Lubricate or replace the bearing before the shaft locks up.",
      ];
      confidence = 0.91;
    } else if (reading.temperature_c > 60.0 && reading.current_a > 3.5) {
      root_cause = "Thermal Overload (Real Mechanical Load)";
      physical_explanation = `Temperature is high (${reading.temperature_c}°C) AND current jumped to ${reading.current_a}A (> 3.5A). Real heat is building up under load.`;
      recommended_actions = [
        "Check the drive shaft for jams or heavy friction.",
        "Clean the cooling fan/vents and lower load until temp drops below 50°C.",
      ];
      confidence = 0.94;
    } else if (reading.temperature_c > 60.0 && reading.current_a <= 3.5) {
      root_cause = "Temperature Sensor Calibration Drift (cảm biến báo sai)";
      physical_explanation = `Temperature reads ${reading.temperature_c}°C, yet current (${reading.current_a}A <= 3.5A) and vibration stay calm. Likely a faulty sensor offset.`;
      recommended_actions = [
        "Double-check the motor case with an IR thermometer.",
        "Check sensor wiring and recalibrate the ESP32 ADC offset.",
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
