"""HTTP 契約。計算在 orchestrator，這裡只做轉接。"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.data_store import public_route, route_by_id, routes, routes_doc
from app.eval.runner import run as run_eval
from app.iot.sensors import read_sensors
from app.knowledge.kg import build_graph, query_facts
from app.knowledge.rag import search
from app.llm import answer_knowledge
from app.orchestrator.planner import plan
from app.schemas import PlanRequest

router = APIRouter()


class PlanBody(BaseModel):
    query: str = ""
    route_id: str | None = None
    start_date: str | None = None
    fitness: str | None = None
    party_size: int | None = Field(default=None, ge=1, le=12)
    load_kg: float | None = Field(default=None, ge=0, le=30)
    prior_ams: bool | None = None
    symptoms: list[str] = Field(default_factory=list)
    has_permit: bool | None = None
    has_hut: bool | None = None
    gear: list[str] | None = None
    scenario: str = "normal"
    start_overrides: dict[str, str] = Field(default_factory=dict)
    seed: int = 42


@router.get("/health")
def health() -> dict:
    return {"ok": True, "service": "trailguard", "routes": len(routes())}


@router.get("/routes")
def list_routes() -> dict:
    return {"routes": [public_route(item) for item in routes()]}


@router.post("/plan")
def create_plan(body: PlanBody) -> dict:
    if body.route_id and route_by_id(body.route_id) is None:
        raise HTTPException(status_code=400, detail="找不到這條路線")
    return plan(PlanRequest(**body.model_dump()))


@router.get("/knowledge")
def knowledge(q: str = "", route_id: str | None = None) -> dict:
    question = q or "高山 風險 步程"
    hits = search(question, route_id, limit=6)
    return {"hits": hits, "answer": answer_knowledge(question, hits)}


@router.get("/kg/{route_id}")
def knowledge_graph(route_id: str, scenario: str = "normal") -> dict:
    route = route_by_id(route_id)
    if route is None:
        raise HTTPException(status_code=404, detail="找不到這條路線")
    if scenario not in {"normal", "thunderstorm", "typhoon", "closure", "high_wind"}:
        raise HTTPException(status_code=400, detail="沒有這個情境")
    graph = build_graph(route, scenario, routes_doc()["retrieved_at"])
    graph["facts"] = query_facts(graph)
    return graph


@router.get("/sensors")
def sensors(
    route_id: str = "yushan_main",
    scenario: str = "live",
    tick: int = 0,
    refresh: bool = False,
) -> dict:
    return read_sensors(scenario=scenario, tick=tick, route_id=route_id, force=refresh)


@router.post("/eval")
def evaluate() -> dict:
    return run_eval()
