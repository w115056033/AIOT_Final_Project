"""給 GitHub Pages 用的同一套引擎。瀏覽器把請求編成 JSON 傳進來。"""

import json
import os
from urllib.parse import parse_qs, urlparse

from app.data_store import DATA, public_route, route_by_id, routes, routes_doc
from app.eval.runner import run as run_eval
from app.tools.cwa import enable_live

if ((DATA / "cwa_live.json").exists() or (DATA / "cwa_obs.json").exists()) and not os.environ.get("CWA_API_KEY"):
    os.environ["TRAILGUARD_CWA"] = "file"
else:
    enable_live()

from app.iot.sensors import read_sensors
from app.knowledge.kg import build_graph, query_facts
from app.knowledge.rag import search
from app.llm import answer_knowledge
from app.orchestrator.planner import plan
from app.schemas import PlanRequest
from app.conversation import turn

_SCENARIOS = {"normal", "thunderstorm", "typhoon", "closure", "high_wind"}


def _qs(path: str) -> dict[str, str]:
    parsed = parse_qs(urlparse(path).query)
    return {key: values[-1] for key, values in parsed.items() if values}


def _plan(body: dict) -> dict:
    overrides = {str(key): value for key, value in (body.get("start_overrides") or {}).items()}
    request = PlanRequest(
        query=body.get("query") or "",
        route_id=body.get("route_id"),
        start_date=body.get("start_date"),
        fitness=body.get("fitness"),
        party_size=body.get("party_size"),
        load_kg=body.get("load_kg"),
        prior_ams=body.get("prior_ams"),
        symptoms=list(body.get("symptoms") or []),
        has_permit=body.get("has_permit"),
        has_hut=body.get("has_hut"),
        gear=body.get("gear"),
        scenario=body.get("scenario") or "normal",
        start_overrides=overrides,
        seed=body.get("seed") or 42,
    )
    if request.route_id and route_by_id(request.route_id) is None:
        raise KeyError("找不到這條路線")
    return plan(request)


def dispatch(path: str, body: dict | None) -> dict:
    clean, _, _ = path.partition("?")
    query = _qs(path)
    if clean == "/api/plan":
        return _plan(body or {})
    if clean == "/api/chat":
        return turn(body["message"], body.get("brief", {}), use_llm=False)
    if clean == "/api/knowledge":
        question = query.get("q") or "高山 風險 步程"
        hits = search(question, query.get("route_id"), limit=6)
        return {"hits": hits, "answer": answer_knowledge(question, hits)}
    if clean.startswith("/api/kg/"):
        route_id = clean.removeprefix("/api/kg/")
        scenario = query.get("scenario") or "normal"
        route = route_by_id(route_id)
        if route is None:
            raise KeyError("找不到這條路線")
        if scenario not in _SCENARIOS:
            raise KeyError("沒有這個情境")
        graph = build_graph(route, scenario, routes_doc()["retrieved_at"])
        graph["facts"] = query_facts(graph)
        return graph
    if clean == "/api/sensors":
        return read_sensors(
            scenario=query.get("scenario") or "live",
            tick=int(query.get("tick") or 0),
            route_id=query.get("route_id") or "yushan_main",
            force=query.get("refresh") in {"1", "true", "True"},
        )
    if clean == "/api/eval":
        return run_eval()
    if clean == "/api/routes":
        return {"routes": [public_route(item) for item in routes()]}
    raise KeyError(f"沒有這個介面 {clean}")


def handle(request_json: str) -> str:
    try:
        incoming = json.loads(request_json)
        data = dispatch(incoming["path"], incoming.get("body"))
        return json.dumps({"ok": True, "data": data}, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001 — 回傳給頁面顯示，不讓引擎整頁中斷
        return json.dumps({"ok": False, "detail": str(exc)}, ensure_ascii=False)
