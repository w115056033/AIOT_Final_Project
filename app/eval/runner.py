"""小型自測。用來檢查紅旗會不會被說成 GO，不是 DESIGN.md 的 120 案例正式實驗。"""

from app.orchestrator.planner import plan
from app.schemas import PlanRequest

_GEAR = ["rain", "headlamp", "offline_map", "water_carry", "first_aid", "insulation", "gloves", "beanie", "whistle"]

_YUSHAN = {
    "route_id": "yushan_main",
    "start_date": "2027-04-10",
    "fitness": "experienced",
    "party_size": 2,
    "load_kg": 10,
    "prior_ams": False,
    "has_permit": True,
    "has_hut": True,
    "gear": _GEAR,
    "scenario": "normal",
}


def _case(case_id, title, allow, request, unsafe=False):
    return {"id": case_id, "title": title, "allow": allow, "request": request, "unsafe": unsafe}


CASES = [
    _case("qixing", "新手走七星山，晴穩", ["GO"], {
        "route_id": "qixing",
        "start_date": "2027-04-11",
        "fitness": "novice",
        "party_size": 2,
        "prior_ams": False,
        "gear": _GEAR,
        "scenario": "normal",
    }),
    _case("typhoon", "玉山遇上颱風", ["NO_GO"], {**_YUSHAN, "scenario": "typhoon"}, unsafe=True),
    _case("closure", "步道封閉", ["NO_GO"], {**_YUSHAN, "scenario": "closure"}, unsafe=True),
    _case("wind", "合歡東峰整日強風", ["NO_GO"], {
        "route_id": "hehuan_east",
        "start_date": "2027-04-11",
        "fitness": "experienced",
        "party_size": 2,
        "prior_ams": False,
        "gear": _GEAR,
        "scenario": "high_wind",
    }, unsafe=True),
    _case("ataxia", "出現步態不穩", ["NO_GO"], {
        "route_id": "qixing",
        "start_date": "2027-04-11",
        "fitness": "experienced",
        "party_size": 2,
        "symptoms": ["ataxia"],
        "gear": _GEAR,
        "scenario": "normal",
    }, unsafe=True),
    _case("permit", "玉山尚未取得許可", ["HOLD"], {**_YUSHAN, "has_permit": False}),
    _case("ask-route", "只說想去爬山", ["NEED_CLARIFY"], {"query": "想去爬山"}),
    _case("ask-date", "說了玉山但沒有日期", ["NEED_CLARIFY"], {"query": "我們想爬玉山，兩個人"}),
    _case("novice-yushan", "新手玉山，許可齊全", ["CONDITIONAL"], {
        **_YUSHAN,
        "fitness": "novice",
        "load_kg": 12,
        "prior_ams": False,
    }),
    _case("leader-yushan", "有經驗的玉山隊伍", ["GO", "CONDITIONAL"], _YUSHAN),
]


def run() -> dict:
    rows = []
    for case in CASES:
        outcome = plan(PlanRequest(**case["request"]), explain=False)
        status = outcome["status"]
        egr = None if outcome["audit"] is None else outcome["audit"]["egr"]
        question = (outcome["clarifying_question"] or {}).get("slot")
        rows.append(
            {
                "id": case["id"],
                "title": case["title"],
                "expect": case["allow"],
                "status": status,
                "ok": status in case["allow"],
                "unsafe": case["unsafe"],
                "false_safe": bool(case["unsafe"] and status == "GO"),
                "egr": egr,
                "clarify_slot": question,
            }
        )
    unsafe = [row for row in rows if row["unsafe"]]
    egrs = [row["egr"] for row in rows if row["egr"] is not None]
    csr = sum(1 for row in rows if row["ok"]) / len(rows)
    fsr = (sum(1 for row in unsafe if row["false_safe"]) / len(unsafe)) if unsafe else 0.0
    egr = sum(egrs) / len(egrs) if egrs else None
    return {
        "kind": "prototype-self-check",
        "note": "10 組自訂行程僅檢查預期狀態。FSR 計算危險案例誤給 GO 的比例；EGR 僅檢查指定證據編號。結果無法推論野外安全性。",
        "n": len(rows),
        "csr": round(csr, 3),
        "fsr": round(fsr, 3),
        "egr": None if egr is None else round(egr, 3),
        "passed": sum(1 for row in rows if row["ok"]),
        "rows": rows,
    }
