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
        factors.append(f"最高睡眠海拔 {max_sleep:.0f} m")
    elif 3000 <= max_sleep < 3500:
        score += 1
        factors.append(f"最高睡眠海拔 {max_sleep:.0f} m")
    elif max_sleep >= 3500:
        score += 2
        factors.append(f"最高睡眠海拔 {max_sleep:.0f} m")

    if max_gain > 800:
        score += 2
        factors.append(f"單日睡眠海拔增加 {max_gain:.0f} m，超過 800 m")
    elif max_gain > 500:
        score += 1
        factors.append(f"單日睡眠海拔增加 {max_gain:.0f} m，超過 500 m")

    if summit >= 3800:
        score += 1
        factors.append(f"日間最高點 {summit:.0f} m")
    elif summit >= 3000 and max_sleep < 3000:
        score += 1
        factors.append(f"當日上升到 {summit:.0f} m，沒有高處過夜")

    if prior_ams:
        score += 2
        factors.append("隊伍中有人過去出現過高山症")
    if fitness == "novice" and summit >= 3000:
        score += 1
        factors.append("新手進入 3,000 m 以上")
    if fitness == "novice" and summit >= 3800:
        score += 1
        factors.append("新手挑戰 3,800 m 以上")

    if not factors:
        factors.append("這條路線的海拔與上升速度沒有觸發高山症加分")

    code, label = _level(score)
    severe = sorted(set(symptoms) & SEVERE_SYMPTOMS)
    advice = [
        "有頭痛、噁心就停止上升，在原高度觀察。",
        "症狀沒有緩解就下降，不要為了登頂繼續走。",
    ]
    if code in {"high", "very_high"}:
        advice.insert(0, "登頂是可以放棄的選項。安全候選會優先考慮不登頂。")
    if severe:
        advice = ["已經出現嚴重症狀：立即下降，並聯絡 119。這不是可以走完再看的情況。"]

    return {
        "score": score,
        "level": code,
        "level_label": label,
        "factors": factors,
        "severe_symptoms": severe,
        "advice": advice,
        "medical_note": "這是行前篩檢，不是診斷，也不提供藥物劑量。",
        "prior_sleep_name": route.get("prior_sleep_name") or "",
        "max_sleep_m": max_sleep,
    }
