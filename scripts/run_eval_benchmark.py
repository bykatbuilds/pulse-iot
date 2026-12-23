"""Script đo lường thực nghiệm Precision, Recall, F1-Score và Latency trên 600 mẫu có nhãn lỗi."""

from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pulse_iot.detector import RollingAnomalyDetector
from pulse_iot.models import FaultMode
from pulse_iot.simulator import MotorTelemetrySimulator


def _schedule_fault(tick: int) -> FaultMode:
    if 141 <= tick <= 200:
        return "bearing_wear"
    if 301 <= tick <= 360:
        return "voltage_sag"
    if 451 <= tick <= 520:
        return "overheat"
    return "normal"


def run_benchmark(total_samples: int = 600, seed: int = 42) -> dict[str, float]:
    sim = MotorTelemetrySimulator(node_id="ESP32-BENCH-01", seed=seed)
    detector = RollingAnomalyDetector(window_size=40, min_samples=12, warning_z=2.6, critical_z=3.4)

    tp = fp = fn = tn = 0
    latencies_ms: list[float] = []
    fault_duration = 0

    for step in range(1, total_samples + 1):
        mode = _schedule_fault(step)
        if mode != sim.fault_mode:
            sim.set_fault(mode)
            fault_duration = 0
        if mode != "normal":
            fault_duration += 1

        reading = sim.next_reading()
        t0 = time.perf_counter()
        result = detector.evaluate(reading)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        if step <= detector.min_samples:
            continue

        if mode in ("bearing_wear", "voltage_sag"):
            is_actual = True
        elif mode == "overheat":
            is_actual = fault_duration >= 2
        else:
            is_actual = reading.temperature_c > 48.0

        is_pred = result.status in ("WARNING", "CRITICAL")
        if is_actual and is_pred:
            tp += 1
        elif not is_actual and is_pred:
            fp += 1
        elif is_actual and not is_pred:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    sorted_lat = sorted(latencies_ms)

    return {
        "evaluated_samples": float(tp + fp + fn + tn),
        "tp": float(tp),
        "fp": float(fp),
        "fn": float(fn),
        "tn": float(tn),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "latency_p50_ms": round(sorted_lat[int(0.50 * (len(sorted_lat) - 1))], 4),
        "latency_p95_ms": round(sorted_lat[int(0.95 * (len(sorted_lat) - 1))], 4),
    }


if __name__ == "__main__":
    m = run_benchmark()
    print(f"Evaluated: {int(m['evaluated_samples'])} | TP={int(m['tp'])} FP={int(m['fp'])} FN={int(m['fn'])} TN={int(m['tn'])}")
    print(f"Precision: {m['precision']*100:.2f}% | Recall: {m['recall']*100:.2f}% | F1-Score: {m['f1_score']*100:.2f}%")
    print(f"Latency p50: {m['latency_p50_ms']:.4f} ms | p95: {m['latency_p95_ms']:.4f} ms")
