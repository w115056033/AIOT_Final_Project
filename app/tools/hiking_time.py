"""Tobler 坡度速度、個人化校正與蒙地卡羅。規劃取 P90。"""

import math
import random

from app.data_store import HIKING_VERSION

SURFACE = {"easy": 1.05, "trail": 1.20, "steps": 1.32, "rock": 1.45, "scree": 1.62}
FITNESS = {"novice": 1.35, "intermediate": 1.15, "experienced": 1.00, "leader": 0.95}
REST_PER_HOUR = 10 / 60


def tobler_kmh(slope: float) -> float:
    """W = 6 · exp(−3.5 · |S + 0.05|)，S 為上升為正的坡度。"""
    slope = max(-0.60, min(0.60, slope))
    return 6.0 * math.exp(-3.5 * abs(slope + 0.05))


def _leg_hours(distance_km: float, elev_m: float) -> float:
    if distance_km <= 1e-6:
        return 0.0
    slope = elev_m / (distance_km * 1000.0)
    speed = max(0.35, tobler_kmh(slope))
    return distance_km / speed


def base_hours(distance_km: float, ascent_m: float, descent_m: float) -> float:
    climb = ascent_m + descent_m
    if climb <= 0:
        return _leg_hours(distance_km, 0.0)
    up_km = distance_km * (ascent_m / climb)
    down_km = distance_km - up_km
    return _leg_hours(up_km, ascent_m) + _leg_hours(down_km, -descent_m)


def load_factor(load_kg: float) -> float:
    return 1.0 + max(0.0, load_kg - 8.0) / 5.0 * 0.06


def weather_factor(precip: float, wind_ms: float) -> float:
    factor = 1.0
    if precip >= 0.50:
        factor *= 1.12
    if precip >= 0.75:
        factor *= 1.08
    if wind_ms >= 10:
        factor *= 1.10
    if wind_ms >= 15:
        factor *= 1.08
    return factor


def altitude_factor(end_alt_m: float) -> float:
    if end_alt_m >= 3500:
        return 1.18
    if end_alt_m >= 3000:
        return 1.10
    if end_alt_m >= 2500:
        return 1.04
    return 1.0


def _percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    pos = (len(ordered) - 1) * p
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return ordered[low]
    weight = pos - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def estimate_segments(
    segments: list[dict],
    fitness: str,
    load_kg: float,
    precip: float,
    wind_ms: float,
    seed: int = 42,
    draws: int = 400,
) -> dict:
    fit = FITNESS[fitness]
    load = load_factor(load_kg)
    weather = weather_factor(precip, wind_ms)
    bases: list[float] = []
    drivers: list[str] = []
    for seg in segments:
        moving = base_hours(seg["distance_km"], seg["ascent_m"], seg["descent_m"])
        moving *= SURFACE.get(seg["surface"], 1.2)
        moving *= fit * load * weather * altitude_factor(seg["end_alt_m"])
        minutes = moving * (1 + REST_PER_HOUR) * 60
        bases.append(minutes)
    if fit >= 1.3:
        drivers.append(f"體能係數 {fit:.2f}（新手較慢）")
    elif fit < 1:
        drivers.append(f"體能係數 {fit:.2f}")
    if load > 1.02:
        drivers.append(f"揹負 {load_kg:.0f} kg，係數 {load:.2f}")
    if weather > 1.02:
        drivers.append(f"天氣係數 {weather:.2f}")
    drivers.append("含每小時 10 分鐘休息")
    drivers.append("路面係數：土徑／階梯／岩坡／碎石不同")

    rng = random.Random(seed)
    columns = [[] for _ in segments]
    for _ in range(draws):
        party_noise = rng.lognormvariate(0, 0.10)
        for index, base in enumerate(bases):
            seg_noise = rng.lognormvariate(0, 0.08)
            columns[index].append(base * party_noise * seg_noise)
    totals = [sum(columns[index][draw] for index in range(len(segments))) for draw in range(draws)]

    per_segment = []
    for seg, column, base in zip(segments, columns, bases):
        per_segment.append(
            {
                "seg_id": seg["id"],
                "base_min": round(base, 1),
                "p50_min": round(_percentile(column, 0.50), 1),
                "p90_min": round(_percentile(column, 0.90), 1),
            }
        )
    return {
        "version": HIKING_VERSION,
        "seed": seed,
        "draws": draws,
        "p50_min": round(_percentile(totals, 0.50), 1),
        "p90_min": round(_percentile(totals, 0.90), 1),
        "per_segment": per_segment,
        "drivers": drivers,
        "assumptions": [
            "以 Tobler（1993）坡度步行公式為基準",
            "上下坡分開計算，並依體能、負重、路面、天氣與海拔修正",
            "每小時加計 10 分鐘休息，並以 400 次蒙地卡羅模擬推估時間分布",
            "步程估算未計入突發高山症導致的速度驟降",
            "排程採保守步程（P90），避免以平均速度排程而摸黑",
        ],
    }
