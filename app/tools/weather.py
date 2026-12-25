"""晴穩可改讀中央氣象署一週預報。壓力情境仍疊在本地快照上。"""

import os
from copy import deepcopy

from app.data_store import weather_doc
from app.tools.cwa import forecast_for

SLICES = ("night", "morning", "afternoon")
LABELS = {
    "normal": "晴穩",
    "thunderstorm": "午後雷雨",
    "typhoon": "颱風",
    "closure": "步道封閉",
    "high_wind": "整日強風",
}


def slice_for_clock(clock_min: int) -> str:
    hour = (clock_min // 60) % 24
    if hour < 5:
        return "night"
    if hour < 11:
        return "morning"
    return "afternoon"


def _overlay(base: dict, extra: dict | None) -> dict:
    merged = dict(base)
    if extra:
        merged.update(extra)
    return merged


def _pack(region: str, scenario: str, base_label: str, slices: dict, overlay: dict, meta: dict) -> dict:
    return {
        "region": region,
        "label": base_label,
        "scenario": scenario,
        "typhoon": bool(overlay.get("typhoon", False)),
        "heavy_rain": bool(overlay.get("heavy_rain", False)),
        "issued_at": meta["issued_at"],
        "valid_hours": meta.get("valid_hours", 12),
        "source_name": meta["source_name"],
        "source_url": meta["source_url"],
        "version": meta["version"],
        "note": meta["note"],
        "tier": meta["tier"],
        "live": meta["live"],
        "forecast": meta.get("forecast"),
        "assumption": meta["assumption"],
        "slices": slices,
        "planning": {
            "precip": max(slices[name]["precip"] for name in SLICES),
            "wind_ms": max(slices[name]["wind_ms"] for name in SLICES),
            "gust_ms": max(slices[name]["gust_ms"] for name in SLICES),
            "thunder": max(slices[name]["thunder"] for name in SLICES),
            "vis_m": min(slices[name]["vis_m"] for name in SLICES),
        },
    }


def resolve_weather(region: str, scenario: str, start_date: str | None = None, *, offline: bool = False) -> dict:
    doc = weather_doc()
    regions = doc["regions"]
    if region not in regions:
        raise KeyError(region)
    if scenario not in doc["scenarios"]:
        raise KeyError(scenario)
    base = regions[region]
    overlay = doc["scenarios"][scenario] or {}
    name = LABELS.get(scenario, scenario)
    snapshot_meta = {
        "issued_at": doc["issued_at"],
        "valid_hours": doc["valid_hours"],
        "source_name": doc["source_name"],
        "source_url": doc["source_url"],
        "version": doc["version"],
        "note": "內建天氣情境模擬（非當日即時預報）",
        "tier": "scenario-snapshot",
        "live": False,
        "assumption": (
            f"目前採用「{name}」情境模擬，並非出發當日的中央氣象署預報；出發前兩天請再查最新預報。"
        ),
    }
    if not offline and scenario == "normal" and os.environ.get("TRAILGUARD_CWA"):
        live = forecast_for(region, start_date)
        if live:
            snapshot_meta["forecast"] = {k: live[k] for k in
                ("date", "label", "periods", "issued_at", "source_url", "span", "covered")}
        if live and live.get("covered"):
            return _pack(region, scenario, live["label"], live["slices"], {},
                         live | {"live": True, "forecast": snapshot_meta["forecast"]})
        reason = "目前沒有可用的氣象署預報"
        if live:
            reason = {
                "outside": f"出發日超出氣象署預報範圍（{live['span']}）",
                "incomplete": "氣象署預報未涵蓋出發日所有規劃時段",
                "no_precip": "氣象署尚未提供完整的出發日降雨機率",
            }[live["reason"]]
        snapshot_meta["assumption"] = f"{reason}。步程與風險暫用晴穩情境試算，出發前請重新查核山區天氣。"
    slices = {name: _overlay(base[name], overlay.get(name)) for name in SLICES}
    return _pack(region, scenario, base["label"], slices, overlay, snapshot_meta)


def departure_summary(weather: dict) -> str:
    """Describe real periods only; never present the scenario as the forecast."""
    forecast = weather.get("forecast")
    if not forecast or not forecast["periods"]:
        return weather["assumption"]
    periods = forecast["periods"]
    daytime = next((p for p in periods if p["start"][:10] == forecast["date"] and
                    p["start"][11:16] == "06:00"), periods[0])
    rain = (f"降雨機率 {daytime['precip']:.0%}" if daytime["precip"] is not None else "降雨機率未提供")
    note = "已採用鄉鎮預報，請另查山區天氣。" if weather["live"] else "預報不完整，步程與風險暫用晴穩情境試算。"
    period = daytime["start"][5:16].replace("T", " ").replace("-", "/")
    return (f"{forecast['label']} {period} 起 12 小時："
            f"{daytime['wx']}，平均 {daytime['temp_c']:g}°C，風速 {daytime['wind_ms']:g} m/s，{rain}。"
            f"鄉鎮氣溫不代表山頂。{note}")


def window_score(sl: dict) -> float:
    """只用於溝通。紅旗另走規則，不看這個分數。"""
    wind_norm = min(1.0, sl["gust_ms"] / 15.0)
    vis_norm = min(1.0, max(0.0, (2000 - sl["vis_m"]) / 2000.0))
    score = 0.35 * sl["precip"] + 0.25 * sl["thunder"] + 0.20 * wind_norm + 0.20 * vis_norm
    return round(min(1.0, score), 3)


def window_block(sl: dict, exposure: float, navigation: float) -> list[str]:
    reasons = []
    if sl["thunder"] >= 0.40 and exposure >= 0.45:
        reasons.append("雷雨機率已經到四成，而且這段沒有遮蔽")
    if sl["gust_ms"] > 15 and exposure >= 0.40:
        reasons.append(f"風速每秒 {sl['gust_ms']:.0f} 公尺，超過 15 公尺")
    if sl["vis_m"] < 500 and navigation >= 0.25:
        reasons.append(f"能見度大約 {sl['vis_m']:.0f} 公尺，低於 500 公尺")
    return reasons


def clone_weather(weather: dict) -> dict:
    return deepcopy(weather)
