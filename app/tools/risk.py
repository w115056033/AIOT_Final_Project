"""逐段風險分解。權重版本必須跟著結果走。"""

from app.data_store import RISK_WEIGHTS, WEIGHT_VERSION

PARTY = {"novice": 0.72, "intermediate": 0.48, "experienced": 0.30, "leader": 0.22}


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def terrain_factor(seg: dict) -> float:
    if seg["distance_km"] <= 0:
        return 0.0
    grade = max(seg["ascent_m"], seg["descent_m"]) / (seg["distance_km"] * 1000.0)
    return _clamp(grade / 0.25)


def score_segment(seg: dict, weather_score: float, fitness: str, party_size: int) -> dict:
    party = PARTY[fitness]
    if party_size <= 1:
        party = _clamp(party + 0.12)
    factors = {
        "terrain": round(terrain_factor(seg), 3),
        "weather": round(_clamp(weather_score), 3),
        "exposure": round(_clamp(seg["exposure"]), 3),
        "navigation": round(_clamp(seg["navigation"]), 3),
        "party": round(party, 3),
    }
    total = sum(RISK_WEIGHTS[name] * factors[name] for name in RISK_WEIGHTS)
    return {
        "seg_id": seg["id"],
        "score": round(total, 3),
        "factors": factors,
        "weight_version": WEIGHT_VERSION,
    }


def aggregate(rows: list[dict], durations: dict[str, float]) -> dict:
    weight_sum = 0.0
    score_sum = 0.0
    factor_sum = {name: 0.0 for name in RISK_WEIGHTS}
    for row in rows:
        duration = max(1.0, durations.get(row["seg_id"], 1.0))
        weight_sum += duration
        score_sum += row["score"] * duration
        for name in factor_sum:
            factor_sum[name] += row["factors"][name] * duration
    if weight_sum <= 0:
        return {"score": 0.0, "factors": {name: 0.0 for name in RISK_WEIGHTS}}
    return {
        "score": round(score_sum / weight_sum, 3),
        "factors": {name: round(value / weight_sum, 3) for name, value in factor_sum.items()},
        "weight_version": WEIGHT_VERSION,
    }
