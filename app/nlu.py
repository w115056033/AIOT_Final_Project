"""自然語言只做槽位擷取。數字與放行不在這裡產生。"""

import re
from datetime import date, timedelta

from app.data_store import routes

_ALIASES = [
    ("玉山主峰", "yushan_main"),
    ("玉山", "yushan_main"),
    ("雪山主峰", "xueshan"),
    ("雪山", "xueshan"),
    ("嘉明湖", "jiaming"),
    ("奇萊", "qilai"),
    ("南華", "qilai"),
    ("合歡東峰", "hehuan_east"),
    ("合歡東", "hehuan_east"),
    ("七星", "qixing"),
    ("北大武", "beidawu"),
]

_SYMPTOMS = [
    ("步態不穩", "ataxia"),
    ("走路不穩", "ataxia"),
    ("站不穩", "ataxia"),
    ("休息時呼吸", "dyspnea_rest"),
    ("休息還喘", "dyspnea_rest"),
    ("休息時喘", "dyspnea_rest"),
    ("意識改變", "confusion"),
    ("意識不清", "confusion"),
    ("咳血", "hemoptysis"),
    ("頭痛", "headache"),
]

_PARTY = {"一": 1, "兩": 2, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6}


def _next_date(month: int, day: int, today: date) -> str:
    year = today.year
    try:
        candidate = date(year, month, day)
    except ValueError:
        return ""
    if candidate < today:
        try:
            candidate = date(year + 1, month, day)
        except ValueError:
            return ""
    return candidate.isoformat()


def parse_query(query: str, today: date | None = None) -> dict:
    text = (query or "").strip()
    today = today or date.today()
    found: dict = {
        "route_id": None,
        "start_date": None,
        "fitness": None,
        "party_size": None,
        "prior_ams": None,
        "has_permit": None,
        "has_hut": None,
        "symptoms": [],
        "scenario": None,
        "start_overrides": {},
        "assumptions": [],
    }
    if not text:
        return found

    for alias, route_id in _ALIASES:
        if alias in text and any(item["id"] == route_id for item in routes()):
            found["route_id"] = route_id
            break

    iso = re.search(r"(20\d{2})-(\d{2})-(\d{2})", text)
    if iso:
        found["start_date"] = f"{iso.group(1)}-{iso.group(2)}-{iso.group(3)}"
    else:
        md = re.search(r"(\d{1,2})\s*[/\.月]\s*(\d{1,2})", text)
        if md:
            found["start_date"] = _next_date(int(md.group(1)), int(md.group(2)), today)
        elif "這週末" in text or "這個週末" in text:
            days = (5 - today.weekday()) % 7
            days = 7 if days == 0 else days
            found["start_date"] = (today + timedelta(days=days)).isoformat()
            found["assumptions"].append("「這週末」先當成下一個星期六")

    if any(word in text for word in ("沒有經驗", "沒經驗", "新手", "第一次", "初學", "初階", "沒爬過")):
        found["fitness"] = "novice"
    elif any(word in text for word in ("領隊", "嚮導")):
        found["fitness"] = "leader"
    elif any(word in text for word in ("半經驗", "爬過幾次")):
        found["fitness"] = "intermediate"
    elif any(word in text for word in ("資深", "老手", "有經驗", "熟路")):
        found["fitness"] = "experienced"

    count = re.search(r"(\d+)\s*[人位]", text)
    if count:
        found["party_size"] = int(count.group(1))
    else:
        for word, size in _PARTY.items():
            if f"{word}人" in text or f"{word}位" in text:
                found["party_size"] = size
                break

    if any(word in text for word in ("沒有高山症", "無高山症", "不曾高山症", "沒有高反")):
        found["prior_ams"] = False
    elif any(word in text for word in ("高山症", "高反")):
        found["prior_ams"] = True

    if any(word in text for word in ("沒有許可", "尚未申請", "沒申請", "沒抽到入園", "未取得入園")):
        found["has_permit"] = False
    elif any(word in text for word in ("已許可", "有許可", "已入園", "許可拿到", "抽到入園")):
        found["has_permit"] = True

    if any(word in text for word in ("沒床位", "沒中籤", "未中籤", "山屋沒有")):
        found["has_hut"] = False
    elif any(word in text for word in ("床位有了", "已中籤", "抽到床", "山屋有床")):
        found["has_hut"] = True

    symptoms = []
    for phrase, code in _SYMPTOMS:
        if phrase in text and code not in symptoms:
            symptoms.append(code)
    found["symptoms"] = symptoms

    if "颱風" in text:
        found["scenario"] = "typhoon"
    elif "封閉" in text or "崩塌" in text:
        found["scenario"] = "closure"
    elif "強風" in text or "陣風" in text:
        found["scenario"] = "high_wind"
    elif "雷雨" in text or "午後雷" in text:
        found["scenario"] = "thunderstorm"

    if any(word in text for word in ("八點才", "8點才", "早上八點", "早上8點", "晚出發")):
        found["start_overrides"]["2"] = "08:00"
        found["assumptions"].append("登頂日改為 08:00 出發")

    return found
