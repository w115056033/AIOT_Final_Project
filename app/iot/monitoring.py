"""Monitoring primitives. Never combine real station data with a simulated user."""
import math
import re
from datetime import datetime
from statistics import mean

from app.data_store import route_by_id
from app.iot.sensors import _obs_alerts
from app.tools.cwa import TZ, fresh_observation
from app.tools.hiking_time import weather_factor

SCENES = {"normal", "wind", "storm", "cold", "spo2", "delay", "offline", "live"}


def simulation(scene, elapsed, rid):
    """One synthetic telemetry message; elapsed is simulated seconds."""
    progress = min(1, elapsed / 90)
    phase = min(1, max(0, (elapsed - 10) / 50))
    route = route_by_id(rid)
    base = route["segments"][0]["start_alt_m"]
    packet = {
        "simulated": True, "elapsed": elapsed, "source": "模擬裝置 TG001",
        "wind": round(4 + math.sin(elapsed / 11) + (14 * phase if scene == "wind" else 0), 1),
        "temp": round(12 - (15 * phase if scene == "cold" else progress), 1),
        "rain": round(48 * phase if scene == "storm" else 0, 1),
        "thunder": scene == "storm" and phase > .75,
        "hr": round(102 + 7 * math.sin(elapsed / 14) + (30 * phase if scene == "spo2" else 0)),
        "spo2": round(97 - (10 * phase if scene == "spo2" else progress)),
        "pace": round(1 - (.5 * phase if scene == "delay" else 0), 2),
        "alt": round(base + (route["max_alt_m"] - base) * progress),
        "battery": max(0, 98 - elapsed // 120),
    }
    if scene == "offline" and elapsed >= 30:
        return None
    return packet


def observation(obs, now):
    if not obs or not fresh_observation(obs.get("obs_time"), datetime.fromtimestamp(now, TZ)):
        return {"missing": "測站缺測或資料超過 30 分鐘，請查詢官方資訊。", "source": "CWA"}
    return {
        "simulated": False, "source": obs["station_name"], "station": obs["station_id"],
        "obs_time": obs["obs_time"], "wind": obs["gust_ms"] if obs["gust_ms"] is not None else obs["wind_ms"],
        "temp": obs["temp_c"], "rain": obs["rain_mm"], "thunder": "雷" in (obs.get("weather") or ""),
        "alerts": _obs_alerts(obs), "url": obs["source_url"], "distance": obs.get("distance_km"),
    }


def trend(rows, key):
    values = [p[key] for p in rows[-6:] if p.get(key) is not None]
    if not values:
        return {}
    ewma = values[0]
    for val in values[1:]:
        ewma = 0.4 * val + 0.6 * ewma
    n = len(values)
    mid = (n - 1) / 2
    slope = sum((i - mid) * v for i, v in enumerate(values)) / (sum((i - mid)**2 for i in range(n)) or 1)
    return {"mean": round(mean(values), 2), "ewma": round(ewma, 2),
            "slope": round(slope, 2), "n": n}


def analyze(history, sample, *, advanced=True):
    """Engineering thresholds for demonstrations. A quiet signal cannot authorize a trip."""
    if sample.get("missing"):
        return {"level": "unknown", "reasons": [sample["missing"]], "trends": {}}
    rows = [*history, sample]
    trends = {key: trend(rows, key) for key in ("wind", "temp", "spo2", "pace")}
    critical, watch = [], []
    for flag in sample.get("alerts", []):
        (critical if flag["level"] == "critical" else watch).append(flag["message"])
    wind, temp = sample.get("wind"), sample.get("temp")
    if sample.get("simulated"):
        if wind > 15:
            critical.append("陣風超過 15 m/s，請重新評估暴露路段。")
        if temp <= 0:
            critical.append("氣溫降至冰點或以下，注意結冰與失溫。")
        if sample.get("thunder") or sample["rain"] >= 40:
            critical.append("雷雨或累積雨量達 40 mm，請暫停原計畫。")
        if sample["spo2"] <= 90:
            watch.append("模擬血氧偏低，請確認訊號品質與症狀；數值無法診斷高山症。")
    if advanced:
        if wind is None or temp is None or sample.get("rain") is None:
            watch.append("部分氣象指標缺測，請另查官方資料。")
        if (sample.get("distance") or 0) > 20:
            watch.append("測站距路線代表點超過 20 公里，請另查現地天候。")
        if trends["wind"].get("n", 0) >= 3 and trends["wind"]["slope"] >= .8 and wind is not None and wind >= 9:
            watch.append("風速持續上升，請檢查撤退時間。")
        if trends["temp"].get("n", 0) >= 3 and trends["temp"]["slope"] <= -.8 and temp is not None and temp <= 7:
            watch.append("氣溫持續下降，請確認保暖裝備。")
        if trends["spo2"].get("n", 0) >= 3 and trends["spo2"]["slope"] < -.5 and sample.get("spo2", 100) < 94:
            watch.append("模擬血氧呈下降趨勢，請複測並確認症狀。")
        if sample.get("pace", 1) < .8:
            watch.append("模擬速度低於計畫八成，重新估算時間餘裕。")
    return {"level": "critical" if critical else "watch" if watch else "normal",
            "reasons": critical + watch, "trends": trends}


def reassess(base, reading, analysis):
    """Stress-test the original schedule, without inferring a hiker's actual GPS position."""
    original = base.get("status", "UNASSESSED")
    status = original
    extra = None
    if not reading.get("missing") and base.get("minutes"):
        factor = weather_factor(0, reading.get("wind") or 0) / reading.get("pace", 1)
        extra = round(base["minutes"] * (factor - 1))
    if analysis["level"] == "critical":
        status = "NO_GO"
    elif original != "NO_GO" and (analysis["level"] != "normal" or
                                   (extra is not None and extra > base["buffer"])):
        status = "HOLD"
    return {"status": status, "extra": extra,
            "buffer": base["buffer"] - extra if extra is not None else None}


def _categories(analysis):
    return [re.sub(r"\d+(?:\.\d+)?", "#", text) for text in analysis.get("reasons", [])]


def record(session, reading, now):
    history = session["history"]
    if history and reading.get("obs_time") and history[-1].get("obs_time") == reading["obs_time"] and \
            history[-1].get("station") == reading.get("station"):
        return False
    recent = []
    for row in reversed(history[-5:]):
        if row.get("missing") or row.get("station") != reading.get("station"):
            break
        recent.append(row)
    analysis = analyze(recent[::-1], reading)
    previous = session.get("analysis", {})
    decision = reassess(session["base"], reading, analysis)
    if (analysis["level"] == "normal" and decision["buffer"] is not None and decision["buffer"] < 0):
        analysis.update(level="watch", reasons=["壓力試算的時間餘裕不足，請重新確認折返時間。"])
    changed = (analysis["level"] != previous.get("level") or
               decision["status"] != session.get("decision", {}).get("status") or
               _categories(analysis) != _categories(previous))
    history.append({**reading, "at": now, "level": analysis["level"]})
    del history[:-144]
    session.update(analysis=analysis, decision=decision)
    if changed:
        session["events"].append({"at": now, "level": analysis["level"], "status": decision["status"],
                                  "text": " ".join(analysis["reasons"]) or "本次未觸發監控門檻，仍須確認現場環境。"})
        del session["events"][:-40]
    return changed
