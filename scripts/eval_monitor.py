"""Reproducible synthetic monitoring comparison, independent of the 10 trip checks."""
import json
import random
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.iot.monitoring import analyze

COUNTS = {"normal": 20, "wind": 20, "storm": 20, "cold": 15, "spo2": 15,
          "delay": 10, "offline": 10, "mixed": 10}


def dataset():
    rng = random.Random(42)
    for kind, count in COUNTS.items():
        for index in range(count):
            start = rng.randint(4, 8)
            scale = rng.uniform(.55, 1.35)
            rows = []
            for i in range(20):
                # One offset per trajectory and independent measurement noise.
                delta = min(1, max(0, (i - start + 1) / 8)) * scale
                row = {"simulated": True, "wind": rng.uniform(3, 7), "temp": rng.uniform(9, 12),
                       "rain": 0, "spo2": rng.uniform(95, 98), "pace": rng.uniform(.9, 1.1)}
                if kind in ("wind", "mixed"):
                    row["wind"] += 13 * delta
                if kind in ("cold", "mixed"):
                    row["temp"] -= 13 * delta
                if kind == "storm":
                    row["rain"] = 49 * delta
                    row["thunder"] = delta > .85
                if kind == "spo2":
                    row["spo2"] -= 9 * delta
                if kind == "delay":
                    row["pace"] -= .4 * delta
                if kind == "offline" and i >= start:
                    row = {"missing": "失聯"}
                # Inject isolated sensor spikes in normal traces to test false alarms.
                if kind == "normal" and index % 6 == 0 and i == 12:
                    row["wind"] += 8
                rows.append(row)
            yield kind, start if kind != "normal" else None, rows


def compare():
    results = {}
    for mode in ["static", "threshold", "trend"]:
        tp = fp = fn = tn = 0
        delays = []
        misses = {}
        for kind, onset, rows in dataset():
            alarm = None
            if mode != "static":
                for i, row in enumerate(rows):
                    if mode == "threshold" and row.get("missing"):
                        continue
                    if analyze(rows[:i], row, advanced=mode == "trend")["level"] != "normal":
                        alarm = i
                        break
            if onset is None:
                fp += alarm is not None
                tn += alarm is None
            elif alarm is None or alarm < onset:
                fn += 1
                misses[kind] = misses.get(kind, 0) + 1
            else:
                tp += 1
                delays.append((alarm - onset) * 5)
        results[mode] = dict(tp=tp, fp=fp, fn=fn, tn=tn,
                             precision=round(tp/(tp+fp), 4) if tp+fp else None,
                             recall=round(tp/(tp+fn), 4), f1=round(2*tp/(2*tp+fp+fn), 4),
                             mean_delay_seconds=round(mean(delays), 2) if delays else None, misses=misses)
    return {"kind": "synthetic-monitor-only", "seed": 42, "cases": COUNTS, "results": results}


if __name__ == "__main__":
    text = json.dumps(compare(), indent=2)
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / "monitor.json").write_text(text + "\n", encoding="utf-8")
    print(text)
