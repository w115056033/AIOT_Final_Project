"""Scripted dialogue regression checks. No model, network or real participant data."""
from datetime import date
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.conversation import turn


CASES = {
    "玉山條件": [
        ("下週六四人爬玉山", {"brief.party_size": 4, "brief.start_date": "2027-01-02", "question.slot": "fitness"}),
        ("都是第一次", {"question.slot": "has_permit"}),
        ("已經取得", {"question.slot": "has_hut"}),
        ("有床位", {"question.slot": "prior_ams"}),
        ("都沒有，背8.5公斤", {"brief.prior_ams": False, "brief.load_kg": 8.5, "question": None}),
        ("如果改成六個人", {"preview.party_size": 6, "preview.has_permit": None, "brief.party_size": 4}),
        ("比較方案", {"intent": "COMPARE_PLANS", "brief.has_permit": True}),
        ("改成雪山", {"brief.route_id": "xueshan", "brief.has_hut": None, "question.slot": "has_permit"}),
    ],
    "修改與試算": [
        ("明天兩人第一次走七星山", {"brief.route_id": "qixing", "brief.start_date": "2026-12-26"}),
        ("如果午後雷雨呢？", {"preview.scenario": "thunderstorm", "brief.scenario": "normal"}),
        ("選平衡方案", {"selected": "balanced"}),
        ("我要帶哪些裝備？", {"intent": "GEAR_QUERY", "brief.gear": None}),
        ("開始監控", {"intent": "START_MONITOR", "result": None}),
        ("取消監控", {"intent": "STOP_MONITOR", "result": None}),
        ("重新開始", {"brief.route_id": None}),
    ],
    "安全與否定": [
        ("玉山，我沒有頭痛", {"brief.symptoms": [], "question.slot": "start_date"}),
        ("2月30日", {"brief.start_date": None}),
        ("隊友意識不清", {"result.status": "NO_GO", "question": None}),
        ("改成明天", {"result.status": "NO_GO"}),
        ("重新開始", {"brief.symptoms": []}),
        ("步道封閉", {"result.status": "NO_GO", "question": None}),
    ],
}


def evaluate():
    rows = []
    for case, turns in CASES.items():
        brief = {}
        for text, checks in turns:
            response = turn(text, brief, today=date(2026, 12, 25), use_llm=False)
            brief = response["brief"]
            actual = {}
            for key in checks:
                value = response
                for part in key.split("."):
                    value = value[part] if isinstance(value, dict) and part in value else "<absent>"
                actual[key] = value
            rows.append(dict(case=case, text=text, checks=checks, actual=actual, passed=actual == checks))
    return {"passed": sum(row["passed"] for row in rows), "turns": len(rows), "rows": rows}


if __name__ == "__main__":
    os.environ["TRAILGUARD_CWA"] = ""
    result = evaluate()
    target = ROOT / "results/chat.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(result["passed"], "/", result["turns"], "scripted turns")
    for row in result["rows"]:
        if not row["passed"]:
            print(row)
    sys.exit(result["passed"] != result["turns"])
