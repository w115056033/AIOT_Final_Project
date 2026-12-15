"""行前高山症篩檢。分數用來分級，嚴重症狀不進分數、直接當紅旗。"""

from app.safety.red_flags import SEVERE_SYMPTOMS

LEVELS = (
    (2, "low", "低"),
    (4, "moderate", "中"),
    (6, "high", "高"),
    (99, "very_high", "極高"),
)


def _level(score: int) -> tuple[str, str]:
    for limit, code, label in LEVELS:
        if score <= limit:
            return code, label
    return "very_high", "極高"


def screen_ams(route: dict, fitness: str, prior_ams: bool, symptoms: list[str]) -> dict:
    factors: list[str] = []
    score = 0
    sleeps = [day.get("sleep_alt_m") for day in route["days"] if day.get("sleep_alt_m")]
    max_sleep = max(sleeps) if sleeps else 0
    gains = []
    prev = route.get("prior_sleep_alt_m") or 0
    for day in route["days"]:
        if day.get("sleep_alt_m"):
            gains.append(day["sleep_alt_m"] - prev)
            prev = day["sleep_alt_m"]
    max_gain = max(gains) if gains else 0
    summit = route["max_alt_m"]

    if 2500 <= max_sleep < 3000:
        score += 1
        factors.append(f"最高過夜海拔 {max_sleep:.0f} 公尺")
    elif 3000 <= max_sleep < 3500:
        score += 1
        factors.append(f"最高過夜海拔 {max_sleep:.0f} 公尺")
    elif max_sleep >= 3500:
        score += 2
        factors.append(f"最高過夜海拔 {max_sleep:.0f} 公尺")

    if max_gain > 800:
        score += 2
        factors.append(f"單日過夜海拔上升 {max_gain:.0f} 公尺（超過 800 公尺）")
    elif max_gain > 500:
        score += 1
        factors.append(f"單日過夜海拔上升 {max_gain:.0f} 公尺（超過 500 公尺）")

    if summit >= 3800:
        score += 1
        factors.append(f"白天最高到 {summit:.0f} 公尺")
    elif summit >= 3000 and max_sleep < 3000:
        score += 1
        factors.append(f"當天要爬到 {summit:.0f} 公尺，前一晚沒有睡在高處")

    if prior_ams:
        score += 2
        factors.append("隊伍中有人過去出現過高山症")
    if fitness == "novice" and summit >= 3000:
        score += 1
        factors.append("新手要上 3,000 公尺")
    if fitness == "novice" and summit >= 3800:
        score += 1
        factors.append("新手要上 3,800 公尺")

    if not factors:
        factors.append("此路線海拔與爬升幅度較低，高山症風險因子未加分")

    code, label = _level(score)
    severe = sorted(set(symptoms) & SEVERE_SYMPTOMS)
    advice = [
        "有頭痛、噁心就停止上升，在原高度觀察。",
        "症狀沒有緩解就下降，不要為了登頂繼續走。",
    ]
    if code in {"high", "very_high"}:
        advice.insert(0, "登頂可視狀況放棄，安全方案會優先考慮不登頂。")
    if severe:
        advice = ["已出現嚴重高山症徵兆：請立即下降高度並撥打 119，切勿勉強續行。"]

    return {
        "score": score,
        "level": code,
        "level_label": label,
        "factors": factors,
        "severe_symptoms": severe,
        "advice": advice,
        "medical_note": "本結果僅供行前風險提醒，並非醫療診斷，亦不提供藥物劑量建議。",
        "prior_sleep_name": route.get("prior_sleep_name") or "",
        "max_sleep_m": max_sleep,
    }
