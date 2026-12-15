"""紅旗獨立於分數。成立就覆寫，不進加權。"""

SEVERE_SYMPTOMS = {"ataxia", "dyspnea_rest", "confusion", "hemoptysis"}

SYMPTOM_TEXT = {
    "ataxia": "步態不穩",
    "dyspnea_rest": "休息時呼吸困難",
    "confusion": "意識改變",
    "hemoptysis": "咳血",
    "headache": "頭痛",
}


def evaluate(weather: dict, closed: bool, symptoms: list[str]) -> list[dict]:
    flags = []
    if weather["typhoon"]:
        flags.append(
            {
                "code": "typhoon",
                "severity": "critical",
                "message": "颱風警報期間禁止入山。",
                "action": "請直接延期，待警報解除並確認步道開放後再評估。",
            }
        )
    if weather["heavy_rain"]:
        flags.append(
            {
                "code": "heavy_rain",
                "severity": "critical",
                "message": "豪雨特報期間不宜入山。",
                "action": "請延期，待特報解除後重新評估。",
            }
        )
    if closed:
        flags.append(
            {
                "code": "closure",
                "severity": "critical",
                "message": "步道目前封閉或管制中。",
                "action": "請改期或改走其他開放路線。",
            }
        )
    hit = [code for code in symptoms if code in SEVERE_SYMPTOMS]
    if hit:
        names = "、".join(SYMPTOM_TEXT[code] for code in hit)
        flags.append(
            {
                "code": "medical",
                "severity": "critical",
                "message": f"出現嚴重症狀：{names}。",
                "action": "請立即停止上升、盡快下降高度並撥打 119（本系統不提供用藥劑量建議）。",
            }
        )
    return flags
