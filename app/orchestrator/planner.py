"""Evidence-Grounded Trip Planning。LLM 的位置留給解釋；數字在這裡算出來。"""

import math
import os
import time
from datetime import date

from app.data_store import HIKING_VERSION, WEIGHT_VERSION, routes_doc
from app.evidence.audit import audit
from app.evidence.ledger import Ledger
from app.knowledge.kg import build_graph, query_facts
from app.knowledge.rag import search
from app.nlu import parse_query
from app.orchestrator.policy import next_question
from app.safety.red_flags import evaluate
from app.schemas import PlanRequest
from app.data_store import route_by_id
from app.tools.ams import screen_ams
from app.tools.hiking_time import estimate_segments
from app.tools.optimizer import choose_three
from app.tools.risk import aggregate, score_segment
from app.llm import explain_decision
from app.tools.weather import resolve_weather, slice_for_clock, window_score

SCENARIO_LABEL = {
    "normal": "晴穩",
    "thunderstorm": "午後雷雨",
    "typhoon": "颱風",
    "closure": "步道封閉",
    "high_wind": "整日強風",
}
FIT_LABEL = {
    "novice": "新手",
    "intermediate": "半經驗",
    "experienced": "有經驗",
    "leader": "領隊",
}
DEFAULT_LOAD = {"novice": 12, "intermediate": 11, "experienced": 10, "leader": 10}
FLAG_LABEL = {
    "typhoon": "颱風",
    "heavy_rain": "豪雨",
    "closure": "步道封閉",
    "wind": "強風",
    "medical": "嚴重症狀",
}
VERDICT_LABEL = {
    "GO": "可以出發",
    "CONDITIONAL": "有條件才走",
    "HOLD": "先暫停",
    "NO_GO": "不要出發",
}


def _blank(status: str, state: str, brief: dict, question: dict | None, trace: list[dict]) -> dict:
    return {
        "status": status,
        "state": state,
        "clarifying_question": question,
        "trip_brief": brief,
        "trace": trace,
        "decision": None,
        "candidates": [],
        "recommended_id": None,
        "conflicts": [],
        "knowledge_hits": [],
        "graph_facts": [],
        "checklist": None,
        "emergency_card": None,
        "evidence": [],
        "audit": None,
        "meta": _meta(brief.get("scenario") or "normal", 42),
    }


def _meta(scenario: str, seed: int, weather: dict | None = None) -> dict:
    routes_version = routes_doc()["version"]
    label = SCENARIO_LABEL.get(scenario, scenario)
    if weather and weather.get("assumption"):
        assumption = weather["assumption"]
        snapshot_id = f"{routes_version}+{weather.get('version', 'weather')}"
    else:
        assumption = f"目前採用「{label}」情境模擬，並非出發當日的氣象署預報，出發前兩天請重新確認最新預報。"
        snapshot_id = f"{routes_version}+weather-snap-2026-10-31"
    return {
        "snapshot_id": snapshot_id,
        "seed": seed,
        "hiking_version": HIKING_VERSION,
        "weight_version": WEIGHT_VERSION,
        "scenario": scenario,
        "scenario_label": label,
        "weather_assumption": assumption,
        "disclaimer": "本工具僅供行前評估參考，無法取代領隊現場判斷與專業醫療評估，是否出發請由隊伍自行決定。",
    }


def _merge(req: PlanRequest) -> dict:
    nlu = parse_query(req.query)
    scenario = req.scenario
    if scenario == "normal" and nlu["scenario"]:
        scenario = nlu["scenario"]
    overrides = dict(nlu["start_overrides"])
    overrides.update(req.start_overrides or {})
    fitness = req.fitness or nlu["fitness"]
    symptoms = list(dict.fromkeys([*nlu["symptoms"], *req.symptoms]))
    brief = {
        "query": req.query.strip(),
        "route_id": req.route_id or nlu["route_id"],
        "start_date": req.start_date or nlu["start_date"],
        "fitness": fitness,
        "party_size": req.party_size or nlu["party_size"],
        "load_kg": req.load_kg,
        "prior_ams": req.prior_ams if req.prior_ams is not None else nlu["prior_ams"],
        "symptoms": symptoms,
        "has_permit": req.has_permit if req.has_permit is not None else nlu["has_permit"],
        "has_hut": req.has_hut if req.has_hut is not None else nlu["has_hut"],
        "gear": req.gear,
        "scenario": scenario,
        "start_overrides": overrides,
        "assumptions": list(nlu["assumptions"]),
        "seed": req.seed,
    }
    if brief["start_date"]:
        try:
            date.fromisoformat(brief["start_date"])
        except ValueError:
            brief["start_date"] = None
    return brief


def _gear(route: dict, owned: list[str] | None) -> tuple[list[dict], list[str]]:
    spec = [
        ("rain", "雨衣", True),
        ("headlamp", "頭燈與備用電池", True),
        ("offline_map", "離線地圖或紙本路線圖", True),
        ("water_carry", "水袋或水壺", True),
        ("first_aid", "個人急救包", True),
        ("whistle", "哨子", False),
    ]
    if route["max_alt_m"] >= 2500:
        spec.extend([("insulation", "保暖中層", True), ("gloves", "手套", True)])
    if route["max_alt_m"] >= 3200:
        spec.append(("beanie", "保暖帽", True))
    known = owned is not None
    owned_set = set(owned or [])
    rows = []
    missing = []
    for gid, label, required in spec:
        have = gid in owned_set if known else None
        if required and have is not True:
            missing.append(label)
        rows.append({"id": gid, "item": label, "required": required, "have": have})
    return rows, missing


def _water(candidate: dict) -> dict:
    carry = 0.0
    peak = 0.0
    legs = []
    for day in candidate["days"]:
        for seg in day["segments"]:
            carry += seg["plan_min"] / 60 * 0.4
            peak = max(peak, carry)
            if not str(seg["water"]).startswith("無"):
                legs.append({"to": seg["water"], "liters": round(carry, 1)})
                carry = 0.0
    if carry > 0.05:
        peak = max(peak, carry)
        legs.append({"to": "行程結束前", "liters": round(carry, 1)})
    note = f"取水點之間，每人大約要帶 {peak:.1f} 公升（按每小時 0.4 公升、用計畫時間算）。"
    if peak > 3:
        note += " 超過一般會帶的 3 公升，要加水袋，或提早補水。"
    return {"per_person_peak_l": round(peak, 1), "legs": legs, "note": note}


def _summit_index(candidate: dict, ams_score: int, weather: dict) -> float:
    if not candidate["feasible"] or not candidate["summit"] or candidate["dropped_summit"]:
        return 0.0
    thunder = weather["planning"]["thunder"]
    score = 1.35 - 2.1 * thunder - 0.14 * ams_score
    return round(1 / (1 + math.exp(-score)), 2)


def _risk_for(route: dict, candidate: dict, weather: dict, fitness: str, party_size: int) -> tuple[dict, dict]:
    lookup = {seg["id"]: seg for seg in route["segments"]}
    rows = []
    durations = {}
    for item in candidate["clocks"]:
        seg = lookup[item["id"]]
        sl = weather["slices"][item["window"]]
        row = score_segment(seg, window_score(sl), fitness, party_size)
        rows.append(row)
        durations[seg["id"]] = item["minutes"]
    summary = aggregate(rows, durations) if rows else {"score": 0.0, "factors": {}, "weight_version": WEIGHT_VERSION}
    return summary, {row["seg_id"]: row for row in rows}


def _all_day_gust(route: dict, weather: dict) -> bool:
    exposed = any(seg["exposure"] >= 0.4 for seg in route["segments"])
    if not exposed:
        return False
    return all(weather["slices"][name]["gust_ms"] > 15 for name in ("night", "morning", "afternoon"))


def _decorate(candidate: dict, summary: dict, by_id: dict, ams_score: int, weather: dict) -> dict:
    for day in candidate["days"]:
        for seg in day["segments"]:
            risk = by_id.get(seg["id"])
            seg["risk"] = risk["score"] if risk else None
            seg["risk_factors"] = risk["factors"] if risk else {}
    slacks = [day["slack_min"] for day in candidate["days"]]
    candidate["risk"] = summary
    candidate["time_buffer_min"] = min(slacks) if slacks else 0
    candidate["summit_index"] = _summit_index(candidate, ams_score, weather)
    candidate.pop("clocks", None)
    return candidate


def _recommend(candidates: list[dict], fitness: str, ams_level: str) -> str | None:
    feasible = [item for item in candidates if item["feasible"]]
    if not feasible:
        return None
    prefer_safe = fitness == "novice" or ams_level in {"high", "very_high"}
    order = ["safe", "balanced", "bold"] if prefer_safe else ["balanced", "safe", "bold"]
    for name in order:
        for item in feasible:
            if item["id"] == name:
                return name
    return feasible[0]["id"]


def _public_brief(brief: dict, route: dict | None) -> dict:
    return {
        "query": brief.get("query") or "",
        "route_id": brief.get("route_id"),
        "route_name": route["name"] if route else None,
        "start_date": brief.get("start_date"),
        "fitness": brief.get("fitness"),
        "fitness_label": FIT_LABEL.get(brief.get("fitness") or "", ""),
        "party_size": brief.get("party_size"),
        "load_kg": brief.get("load_kg"),
        "prior_ams": brief.get("prior_ams"),
        "symptoms": brief.get("symptoms") or [],
        "has_permit": brief.get("has_permit"),
        "has_hut": brief.get("has_hut"),
        "scenario": brief.get("scenario"),
        "scenario_label": SCENARIO_LABEL.get(brief.get("scenario") or "", ""),
        "assumptions": brief.get("assumptions") or [],
        "park": route["park"] if route else None,
        "max_alt_m": route["max_alt_m"] if route else None,
    }


def plan(req: PlanRequest, *, explain: bool = True) -> dict:
    started = time.perf_counter()
    brief = _merge(req)
    route = route_by_id(brief["route_id"]) if brief.get("route_id") else None
    question = next_question(brief, route)
    understand_ms = int((time.perf_counter() - started) * 1000)
    trace = [
        {
            "stage": "Understand",
            "detail": _understand_text(brief, route),
            "ms": understand_ms,
        }
    ]
    if question:
        trace.append({"stage": "Clarify", "detail": question["text"], "ms": 0})
        return _blank("NEED_CLARIFY", "Clarify", _public_brief(brief, route), question, trace)

    assert route is not None
    if brief["party_size"] is None:
        brief["party_size"] = 2
        brief["assumptions"].append("沒寫人數，先用 2 人算")
    if brief["load_kg"] is None:
        brief["load_kg"] = DEFAULT_LOAD[brief["fitness"]]
        brief["assumptions"].append(f"沒寫揹多重，先用 {brief['load_kg']:.0f} 公斤算")

    t0 = time.perf_counter()
    trace.append(
        {
            "stage": "Plan",
            "detail": "依序檢核步程、天氣、高山症風險、入園許可與山屋床位，並排出三種節奏方案。",
            "ms": int((time.perf_counter() - t0) * 1000),
        }
    )

    t0 = time.perf_counter()
    weather = resolve_weather(route["region"], brief["scenario"], brief.get("start_date"))
    closed = brief["scenario"] == "closure"
    knowledge = search(
        " ".join(
            [
                brief["query"],
                route["name"],
                route["summit"],
                "高山症 步程 許可 天氣 撤退",
            ]
        ),
        route["id"],
        limit=4,
    )
    graph = build_graph(route, brief["scenario"], routes_doc()["retrieved_at"])
    trace.append(
        {
            "stage": "Acquire",
            "detail": (
                f"查詢{route['name']}、{weather['label']}的「{SCENARIO_LABEL[brief['scenario']]}」天氣，"
                f"以及 {len(knowledge)} 筆知識資料。"
                + ("已取得中央氣象署一週預報。" if weather.get("live") else "目前採用情境模擬天氣（非即時預報）。")
            ),
            "ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }
    )

    t0 = time.perf_counter()
    estimate = estimate_segments(
        route["segments"],
        brief["fitness"],
        float(brief["load_kg"]),
        weather["planning"]["precip"],
        weather["planning"]["wind_ms"],
        seed=brief["seed"],
    )
    times = {row["seg_id"]: row for row in estimate["per_segment"]}
    ams = screen_ams(route, brief["fitness"], bool(brief["prior_ams"]), brief["symptoms"])
    flags = evaluate(weather, closed, brief["symptoms"])
    if _all_day_gust(route, weather):
        flags.append(
            {
                "code": "wind",
                "severity": "critical",
                "message": f"無遮蔽路段整日陣風超過 15 m/s（最高 {weather['planning']['gust_ms']:.0f} m/s）。",
                "action": "建議改期，或改走有遮蔽、海拔較低的路線。",
            }
        )
    force_drop = ams["score"] >= 7
    candidates = choose_three(route, times, weather, brief["start_overrides"], force_drop)
    decorated = []
    for candidate in candidates:
        summary, by_id = _risk_for(route, candidate, weather, brief["fitness"], int(brief["party_size"]))
        decorated.append(_decorate(candidate, summary, by_id, ams["score"], weather))
    trace.append(
        {
            "stage": "Analyze",
            "detail": (
                f"以 {estimate['draws']} 次模擬估算步程："
                f"一般約 {estimate['p50_min']:.0f} 分鐘，保守估計 {estimate['p90_min']:.0f} 分鐘；"
                f"高山症風險評估為「{ams['level_label']}」（{ams['score']} 分）。"
            ),
            "ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }
    )

    t0 = time.perf_counter()
    recommended = _recommend(decorated, brief["fitness"], ams["level"])
    decision = _decide(brief, route, decorated, flags, ams, recommended, weather)
    if recommended is None:
        feasible_ids = [item["id"] for item in decorated if item["feasible"]]
        recommended = feasible_ids[0] if feasible_ids else decorated[0]["id"]
    chosen = next(item for item in decorated if item["id"] == recommended)
    gear_rows, missing_gear = _gear(route, brief["gear"])
    if missing_gear and decision["verdict"] == "GO":
        decision = {
            "verdict": "CONDITIONAL",
            "headline": "裝備還沒齊，先不要把它當成可以出發。",
            "reasons": decision["reasons"] + [f"還缺：{'、'.join(missing_gear)}。"],
        }
    water = _water(chosen)
    trace.append(
        {
            "stage": "Generate",
            "detail": "已產出安全、平衡、進取三種方案，並標註未達標條件。",
            "ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }
    )

    t0 = time.perf_counter()
    ledger = Ledger()
    claims = _record(ledger, brief, route, weather, estimate, ams, decorated, decision, flags)
    checked = audit(claims, ledger)
    for row in ledger.rows:
        if row["source"]["tier"] == "scenario-snapshot":
            row["status"] = "待查證"
            row["note"] = (row["note"] + " " if row["note"] else "") + "情境假設，不可當成出發日預報。"
    trace.append(
        {
            "stage": "Verify",
            "detail": _verify_text(decision, flags, checked),
            "ms": max(1, int((time.perf_counter() - t0) * 1000)),
        }
    )
    state = {"NO_GO": "Blocked", "HOLD": "Hold", "CONDITIONAL": "Done", "GO": "Done"}[decision["verdict"]]
    card = _emergency(brief, route, decision, chosen, ams)
    profile = _profile(route)
    outcome = {
        "status": decision["verdict"],
        "state": state,
        "clarifying_question": None,
        "trip_brief": _public_brief(brief, route),
        "trace": trace,
        "decision": {**decision, "red_flags": flags, "ams": ams},
        "candidates": decorated,
        "recommended_id": recommended,
        "profile": profile,
        "conflicts": _conflicts(route),
        "knowledge_hits": knowledge,
        "graph_facts": query_facts(graph),
        "checklist": {"gear": gear_rows, "missing": missing_gear, "water": water},
        "emergency_card": card,
        "evidence": ledger.to_list(),
        "audit": {"claims": checked["claims"], "dropped": checked["dropped"], "egr": checked["egr"]},
        "method": {
            "hiking": "依坡度估算速度，再看體能、揹負、路面、天氣和海拔。每走 1 小時加 10 分鐘休息，重複估算後取出一般時間和要預留的時間。",
            "risk": "風險分數整合地形、天氣、暴露感、導航難度與隊伍經驗（目前為初始權重，僅供方案間比較；颱風與封閉等紅旗條件會直接否決，不參與加權）。",
            "ams": "看睡覺的海拔、一天上升多少、白天最高點、以前有沒有高山症，以及是不是新手。嚴重症狀不計分，直接判定不能再往上。",
            "optimizer": "許可、床位、可走的時段、最晚要到的時間，少一項就不能排成可以走。保守走法排不出來時，會改成不登頂再試一次。",
        },
        "drivers": estimate["drivers"],
        "assumptions": estimate["assumptions"] + brief["assumptions"],
        "explanation": None,
        "meta": _meta(brief["scenario"], brief["seed"], weather),
    }
    outcome["meta"]["llm"] = "skipped"
    if explain:
        text = explain_decision(_speech_packet(outcome))
        if text:
            outcome["explanation"] = text
            outcome["meta"]["llm"] = "explained"
        elif os.environ.get("LLM_API_KEY", "").strip():
            outcome["meta"]["llm"] = "failed"
    return outcome


def _speech_packet(outcome: dict) -> dict:
    chosen = next(item for item in outcome["candidates"] if item["id"] == outcome["recommended_id"])
    return {
        "status": outcome["status"],
        "headline": outcome["decision"]["headline"],
        "reasons": outcome["decision"]["reasons"],
        "red_flags": [flag["message"] for flag in outcome["decision"]["red_flags"]],
        "recommended": {
            "name": chosen["name"],
            "feasible": chosen["feasible"],
            "risk": chosen["risk"]["score"],
            "blocks": chosen.get("blocks") or [],
        },
        "evidence": [
            {
                "claim": row["claim"],
                "value": row["value"],
                "source": row["source"]["name"],
            }
            for row in outcome["evidence"][:8]
        ],
        "weather": outcome["meta"]["weather_assumption"],
    }


def _understand_text(brief: dict, route: dict | None) -> str:
    parts = []
    if route:
        parts.append(route["name"])
    if brief.get("start_date"):
        parts.append(brief["start_date"])
    if brief.get("fitness"):
        parts.append(FIT_LABEL[brief["fitness"]])
    if brief.get("party_size"):
        parts.append(f"{brief['party_size']} 人")
    if not parts:
        return "還沒有足夠的行程資料，先補最關鍵的一項。"
    return "這次是" + "、".join(parts) + "。"


def _decide(brief, route, candidates, flags, ams, recommended, weather) -> dict:
    if flags:
        return {
            "verdict": "NO_GO",
            "headline": "觸發安全紅旗，建議取消或改期。",
            "reasons": [flag["message"] + flag["action"] for flag in flags],
        }
    if route["permit_required"] and brief["has_permit"] is False:
        return {
            "verdict": "HOLD",
            "headline": "尚未取得入園許可，行程先暫緩。",
            "reasons": ["尚未取得入園許可，無法排定行程，請取得許可後再出發。"],
        }
    if route["hut_required"] and brief["has_hut"] is False:
        return {
            "verdict": "HOLD",
            "headline": f"{route['hut_name']}沒有床位，無法排定過夜行程。",
            "reasons": ["沒有床位請改期，或改走不用過夜的路線。"],
        }
    feasible = [item for item in candidates if item["feasible"]]
    if not feasible:
        reasons = []
        for item in candidates:
            if item["blocks"]:
                reasons.append(f"{item['name']}：{item['blocks'][0]}")
        return {
            "verdict": "HOLD",
            "headline": "三種方案均無法滿足時間或天候條件。",
            "reasons": reasons or ["目前沒有方案能同時趕上截止時間並避開高風險時段。"],
        }
    reasons = []
    verdict = "GO"
    headline = f"依目前「{SCENARIO_LABEL[brief['scenario']]}」天氣條件，可照建議方案出發。"
    if ams["level"] in {"high", "very_high"}:
        verdict = "CONDITIONAL"
        headline = "爬升與過夜海拔壓力偏高，建議採安全方案，登頂視現場狀況調整。"
        reasons.append("高山症風險為" + ams["level_label"] + "：" + "、".join(ams["factors"][:3]) + "。")
    chosen = next(item for item in candidates if item["id"] == recommended)
    if chosen["risk"]["score"] >= 0.58 and verdict == "GO":
        verdict = "CONDITIONAL"
        headline = "這條路線風險偏高，出發請預留更早的折返點。"
        reasons.append(f"建議方案的風險分數為 {chosen['risk']['score']:.2f}，已超過 0.58。")
    if brief["scenario"] == "thunderstorm":
        if verdict == "GO":
            verdict = "CONDITIONAL"
            headline = "上午仍可通行，下午請避開暴露稜線。"
        reasons.append("午後雷雨機率偏高，需提早於中午前通過暴露稜線。")
    if chosen["dropped_summit"]:
        reasons.append("建議方案不含登頂。")
    if not reasons and verdict == "GO":
        if route["permit_required"] and route["hut_required"]:
            reasons.append("未觸發安全紅旗，入園許可與山屋床位已確認，建議方案可於每日截止時間前完成。")
        elif route["permit_required"]:
            reasons.append("未觸發安全紅旗，入園許可已確認，建議方案可於每日截止時間前完成。")
        else:
            reasons.append("未觸發安全紅旗，建議方案可於每日截止時間前完成。")
        if weather.get("live"):
            reasons.append("此判定依據最新氣象署預報，若預報變動請重新評估。")
        else:
            reasons.append("此判定僅適用於目前的模擬天氣，出發前請核對最新預報。")
    return {"verdict": verdict, "headline": headline, "reasons": reasons}


def _record(ledger, brief, route, weather, estimate, ams, candidates, decision, flags) -> list[dict]:
    doc = routes_doc()
    geom = ledger.add(
        "geom",
        "路線的距離與海拔",
        route["name"],
        doc["source_name"],
        doc["source_url"],
        "open-data",
        doc["retrieved_at"],
        0.7,
        note="距離與海拔為教學快照",
    )
    model = ledger.add(
        "model",
        "步行時間怎麼估",
        "依坡度估算，再留比較慢的時間",
        "1993 年的坡度步行公式，再加上路面和休息",
        "",
        "model",
        "1993-01-01",
        0.65,
        note="；".join(estimate["assumptions"]),
    )
    wx = ledger.add(
        "wx",
        "用的天氣",
        f"{weather['label']}／{SCENARIO_LABEL[brief['scenario']]}",
        weather["source_name"],
        weather["source_url"],
        weather.get("tier", "scenario-snapshot"),
        weather["issued_at"],
        0.7 if weather.get("live") else 0.45,
        note=weather.get("note") or "原型情境，未呼叫即時 API",
    )
    ams_id = ledger.add(
        "ams",
        "高山症行前篩檢",
        f"{ams['level_label']}／{ams['score']}",
        "WMS 2019 原則與玉山國家公園衛教的規則化",
        "https://www.ysnp.gov.tw/StaticPage/MountainSickness",
        "peer-reviewed",
        "2019-04-01",
        0.6,
        note=ams["medical_note"],
    )
    permit_id = ledger.add(
        "permit",
        "入園許可",
        "需要入園許可（已取得）" if route["permit_required"] and brief["has_permit"] else (
            "需要入園許可（尚未取得）" if route["permit_required"] else "免申請入園許可"
        ),
        "使用者陳述與路線規範快照",
        route["official_url"],
        "user" if route["permit_required"] else "official",
        brief["start_date"] + "T00:00:00+08:00",
        0.8 if route["permit_required"] else 0.7,
    )
    claims = [
        {"claim": "高山症篩檢分數", "value": str(ams["score"]), "evidence_ids": [ams_id]},
        {"claim": "用的天氣", "value": SCENARIO_LABEL[brief["scenario"]], "evidence_ids": [wx]},
        {"claim": "許可", "value": "見入園許可那一列", "evidence_ids": [permit_id]},
    ]
    for row in estimate["per_segment"]:
        claims.append(
            {
                "claim": f"{next((seg['name'] for seg in route['segments'] if seg['id'] == row['seg_id']), '這段路')}要預留的時間",
                "value": f"{row['p90_min']:.0f} 分",
                "evidence_ids": [geom, model, wx],
            }
        )
    for candidate in candidates:
        claims.append(
            {
                "claim": f"{candidate['name']}風險",
                "value": f"{candidate['risk']['score']:.2f}",
                "evidence_ids": [geom, model, wx],
            }
        )
    flag_id = ledger.add(
        "flag",
        "安全紅旗檢查",
        "有：" + "、".join(FLAG_LABEL.get(flag["code"], flag["code"]) for flag in flags) if flags else "無",
        "行前安全規則，由程式判定",
        "",
        "domain",
        "2026-10-31",
        0.9,
    )
    claims.append({"claim": "決策", "value": decision["verdict"], "evidence_ids": [flag_id, wx, permit_id]})
    return claims


def _verify_text(decision, flags, checked) -> str:
    flag_text = "觸發安全紅旗，直接判定不要出發。" if flags else "未觸發安全紅旗。"
    covered = "所有數值均已核對資料來源。" if checked["egr"] >= 1 else "部分數值缺少資料來源。"
    return f"{flag_text}{covered}結論：{VERDICT_LABEL.get(decision['verdict'], decision['verdict'])}。"


def _conflicts(route: dict) -> list[dict]:
    raw = route.get("water_conflict")
    if not raw:
        return []
    return [
        {
            "topic": "水源",
            "official": raw["official"],
            "community": raw["community"],
            "community_observed_at": raw.get("community_observed_at"),
        }
    ]


def _profile(route: dict) -> list[dict]:
    points = [
        {
            "name": route["trailhead"],
            "alt": route["segments"][0]["start_alt_m"],
            "dist": 0.0,
            "risk": 0.15,
        }
    ]
    dist = 0.0
    for seg in route["segments"]:
        dist += seg["distance_km"]
        points.append(
            {
                "name": seg["name"].split("→")[-1].strip(),
                "alt": seg["end_alt_m"],
                "dist": round(dist, 2),
                "risk": seg["exposure"],
                "seg_id": seg["id"],
            }
        )
    return points


def _emergency(brief, route, decision, chosen, ams) -> dict:
    retreat = route["trailhead"]
    turnaround = chosen["days"][0]["deadline"] if chosen["days"] else ""
    for day in chosen["days"]:
        for seg in day["segments"]:
            retreat = seg["retreat"]
            turnaround = seg["turnaround"]
            if seg.get("role") == "summit":
                break
        else:
            continue
        break
    return {
        "route": route["name"],
        "date": brief["start_date"],
        "party": f"{brief['party_size']} 人・{FIT_LABEL[brief['fitness']]}",
        "verdict": decision["verdict"],
        "headline": decision["headline"],
        "retreat": retreat,
        "turnaround": turnaround,
        "comms": route["comms"],
        "call": "119",
        "symptoms": "、".join(ams["advice"]),
        "script": (
            f"若超過 {turnaround} 仍未離開折返點，或逾時未回報，請打 119。"
            f"最後已知路線是{route['name']}，撤退點設在{retreat}。"
            "請說明人數、傷情、剩餘電量與最後通過的地名。"
        ),
        "disclaimer": "緊急時請優先撥打 119 並依現場狀況應變；本卡僅供參考，請務必攜帶離線地圖，且本系統不提供用藥建議。",
    }


def slice_name(clock_min: int) -> str:
    return slice_for_clock(clock_min)
