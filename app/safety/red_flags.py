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
                "message": "颱風警報期間不進山。",
                "action": "改期。其他條件再好也不能抵銷颱風。",
            }
        )
    if weather["heavy_rain"]:
        flags.append(
            {
                "code": "heavy_rain",
                "severity": "critical",
                "message": "豪雨特報期間不進山。",
                "action": "改期。等特報解除後再算一次。",
            }
        )
    if closed:
        flags.append(
            {
                "code": "closure",
                "severity": "critical",
                "message": "步道封閉或管制中。",
                "action": "不能出發，或改走還沒封閉的路。封閉不是把風險加幾分就好。",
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
                "action": "馬上停止往上並下山，打 119。這裡不會告訴你吃什麼藥。",
            }
        )
    return flags
