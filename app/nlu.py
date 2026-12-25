"""自然語言只做槽位擷取。數字與放行不在這裡產生。"""

import re
from datetime import date, datetime, timedelta, timezone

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
    ("走不穩", "ataxia"),
    ("走路不穩", "ataxia"),
    ("站不穩", "ataxia"),
    ("(?:休息|靜止|靜息)(?:時|後)?(?:仍然|還是|也|仍|還)?(?:呼吸困難|喘不過氣|很喘|會喘)", "dyspnea_rest"),
    ("休息還喘", "dyspnea_rest"),
    ("休息時喘", "dyspnea_rest"),
    ("意識改變", "confusion"),
    ("意識不清", "confusion"),
    ("昏迷", "confusion"),
    ("咳血", "hemoptysis"),
    ("頭痛", "headache"),
]

_PARTY = {"十二": 12, "十一": 11, "十": 10, "一": 1, "兩": 2, "二": 2,
          "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
NUMBER = r"\d+|" + "|".join(_PARTY)
TW = timezone(timedelta(hours=8))

_PERMIT = r"(?:入園(?:許可證?|證)?|許可證?)"
_HUT = r"(?:(?:排雲|三六九)?(?:山屋|山莊)(?:的?床位)?|排雲|床位)"
_BOOKING_TERMS = (("has_permit", _PERMIT), ("has_hut", _HUT))
_JOIN = r"(?:跟|和|及|、|與|還有)"
_BOTH = rf"(?:{_PERMIT}{_JOIN}{_HUT}|{_HUT}{_JOIN}{_PERMIT})"
_DONE = r"(?:申請好|申請成功|申請到|辦好|辦妥|搞定|取得|拿到|抽到|訂到|訂好|核准|通過)"
_PENDING = re.compile(
    r"待審|審核中|審查中|候補|尚待確認|待核准|在(?:等|審核|審查)|等(?:待)?(?:核准|審核|抽籤|結果|通知)"
    r"|(?:沒(?:有)?|未)(?:核准|確定|確認|通過|出結果|收到(?:核准|結果|通知))"
    r"|不確定|不清楚|不知道|不曉得|可能|應該"
)
_NOT_A_REPORT = re.compile(
    r"是否|有沒有|嗎|[？?]|請問|怎麼|如何|等我|等到|"
    rf"(?:打算|預計|準備|想|要|會|得|需要|記得)(?:先)?{_DONE}"
)


def _bookings(text: str) -> dict:
    """A shared verb applies to both named items. None explicitly clears a stale answer."""
    updates = {}
    last = ()
    for clause in re.split(r"[，。；,;]|但是|不過|但", re.sub(r"\s+", "", text)):
        if not clause:
            continue
        keys = tuple(key for key, term in _BOOKING_TERMS if re.search(term, clause))
        if not keys:
            if last and _PENDING.search(clause):
                updates.update(dict.fromkeys(last))
            elif last and re.search(r"被退回|遭拒|被取消|沒過|未通過", clause):
                updates.update(dict.fromkeys(last, False))
            elif re.search(r"沒中籤|未中籤", clause):
                updates["has_hut"] = False
            elif "已中籤" in clause:
                updates["has_hut"] = True
            last = ()
            continue
        last = keys
        if _PENDING.search(clause):
            updates.update(dict.fromkeys(keys))
            continue
        if _NOT_A_REPORT.search(clause):
            continue
        # Match the pair first so a single "申請好" can cover 入園跟床位 in either order.
        for match in re.finditer(rf"{_BOTH}|{_PERMIT}|{_HUT}", clause):
            target = match[0]
            before, after = clause[:match.start()], clause[match.end():]
            affected = [key for key, term in _BOOKING_TERMS if re.search(term, target)]
            if re.match(rf"沒有(?:{_PERMIT}|{_HUT})", after):
                after = ""  # 有許可沒有床位
            # A verb between separate items may belong to the first, e.g. 床位沒抽到入園有了.
            if len(keys) > 1 and len(affected) == 1 and re.match(r"(?:也|都)?(?:有了|已|還沒|沒|未)", after):
                before = ""
            if (re.search(rf"(?:沒(?:有)?|未|無)(?:{_DONE}|申請)?了?$", before)
                    or re.match(r"(?:都|也|已經|已|被)?(?:還沒|尚未|沒(?!問題)|未|取消|失效|被取消|被退回|遭拒)", after)):
                value = False
            elif (re.search(rf"{_DONE}了?$", before)
                  or re.match(rf"(?:都|也)?(?:已經|已)?(?:{_DONE}|中籤|有了|有$|確認了)", after)
                  or (before.endswith("已") and target == "許可")
                  or (before.endswith("有") and target != "入園")):
                value = True
            elif "申請" in before or "申請" in after or "送件" in clause:
                value = None
            else:
                continue
            updates.update(dict.fromkeys(affected, value))
    return updates


def number(value: str) -> int:
    return int(value) if value.isdigit() else _PARTY[value]


def affirmed(text: str, phrase: str) -> bool:
    for match in re.finditer(phrase, text):
        before = text[:match.start()]
        if not re.search(r"(?:沒有|沒|無|否認|並非|不會|未)(?:出現|遇到|發生|任何|感到|人)?\s*$", before):
            return True
    return False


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
    today = today or datetime.now(TW).date()
    found: dict = {
        "route_id": None,
        "start_date": None,
        "fitness": None,
        "party_size": None,
        "load_kg": None,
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

    matches = [(text.rfind(alias), rid) for alias, rid in _ALIASES if alias in text]
    if matches and max(matches)[1] in {r["id"] for r in routes()}:
        found["route_id"] = max(matches)[1]

    iso = re.search(r"(20\d{2})-(\d{2})-(\d{2})", text)
    if iso:
        found["start_date"] = f"{iso.group(1)}-{iso.group(2)}-{iso.group(3)}"
    else:
        md = re.search(r"(?<!\d)(\d{1,2})\s*[/\.月]\s*(\d{1,2})(?!\d|\s*(?:公斤|kg|千克))", text, re.I)
        if md:
            found["start_date"] = _next_date(int(md.group(1)), int(md.group(2)), today)
        elif weekday := re.search(r"(下下|下|本|這)(?:個)?(?:週|周|星期|禮拜)([一二三四五六日天末])", text):
            weeks = {"下下": 2, "下": 1}.get(weekday[1], 0)
            day = "一二三四五六日".index(weekday[2].replace("末", "六").replace("天", "日"))
            found["start_date"] = (today + timedelta(days=weeks * 7 + day - today.weekday())).isoformat()
            if weekday[2] == "末":
                found["assumptions"].append("週末暫按星期六，請確認日期")
        elif relative := re.search("今天|明天|後天", text):
            found["start_date"] = (today + timedelta(days=["今天", "明天", "後天"].index(relative[0]))).isoformat()

    if (re.search(r"沒(?:有)?(?:什麼|甚麼|啥|多少|太多)?(?:登山|爬山|高山|百岳)?經驗|經驗(?:很少|不多|有限)", text)
            or any(word in text for word in ("新手", "第一次", "初學", "初階", "沒爬過"))):
        found["fitness"] = "novice"
    elif any(word in text for word in ("領隊", "嚮導")):
        found["fitness"] = "leader"
    elif any(word in text for word in ("半經驗", "爬過幾次")):
        found["fitness"] = "intermediate"
    elif any(word in text for word in ("資深", "老手", "有經驗", "熟路")):
        found["fitness"] = "experienced"

    count = re.search(rf"(-?\d+|{NUMBER})\s*(?:個?[人位]|個(?:都是?|是)?(?:新手|小白|老手)|位新手)", re.split("改成|改為|變成|變為", text)[-1])
    if count and "其中" not in text.split(count[0])[0][-4:]:
        found["party_size"] = int(count[1]) if count[1].startswith("-") else number(count[1])
    weight = re.search(rf"(-?\d+(?:\.\d+)?|{NUMBER})\s*(?:公斤|kg|千克)", text, re.I)
    if weight:
        found["load_kg"] = number(weight[1]) if weight[1] in _PARTY else float(weight[1])

    if any(affirmed(text, phrase) for phrase in (r"(?:得過|曾有|患過|有過|以前有)高(?:山症|反)",
                                               r"(?<!沒)有高(?:山症|反)")):
        found["prior_ams"] = True
    elif re.search(r"(?:沒有|無|不曾|沒)(?:人|得過|有過|曾經|發生過|有)*高(?:山症|反)", text):
        found["prior_ams"] = False

    bookings = _bookings(text)
    found.update(bookings)
    if recheck := [key for key, value in bookings.items() if value is None]:
        found["recheck"] = recheck
    for clause in re.split(r"[，。；,;]", text):
        if re.search(r"不確定|不清楚|不知道|是否|有沒有|嗎|[？?]", clause) and re.search("高山症|高反", clause):
            found["prior_ams"] = None

    symptoms = []
    for phrase, code in _SYMPTOMS:
        if affirmed(text, phrase) and code not in symptoms:
            symptoms.append(code)
    found["symptoms"] = symptoms

    if affirmed(text, "颱風"):
        found["scenario"] = "typhoon"
    elif affirmed(text, "封閉|崩塌"):
        found["scenario"] = "closure"
    elif affirmed(text, "強風|陣風"):
        found["scenario"] = "high_wind"
    elif affirmed(text, "雷雨|午後雷"):
        found["scenario"] = "thunderstorm"

    if any(word in text for word in ("八點才", "8點才", "早上八點", "早上8點", "晚出發", "08:00", "8:00")):
        found["start_overrides"]["2"] = "08:00"
        found["assumptions"].append("登頂日改為 08:00 出發")

    return found
