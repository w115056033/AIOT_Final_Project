"""HTTP 契約。計算在 orchestrator，這裡只做轉接。"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.conversation import turn
from app.orchestrator.planner import FIT_LABEL, SCENARIO_LABEL

from app.data_store import public_route, route_by_id, routes, routes_doc
from app.eval.runner import run as run_eval
from app.iot.sensors import read_sensors
from app.knowledge.kg import build_graph, query_facts
from app.knowledge.rag import search
from app.llm import answer_knowledge, configured
from app.orchestrator.planner import plan
from app.schemas import PlanRequest

router = APIRouter()


class PlanBody(BaseModel):
    query: str = Field("", max_length=1500)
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

    @field_validator("start_date")
    @classmethod
    def valid_date(cls, value):
        from datetime import date
        if value is not None and (date.fromisoformat(value).isoformat() != value or value > "9999-12-27"):
            raise ValueError("出發日期格式錯誤")
        return value

    @field_validator("fitness", "route_id", "scenario")
    @classmethod
    def supported(cls, value, info):
        if value is not None and not {
            "fitness": value in FIT_LABEL, "route_id": bool(route_by_id(value)),
            "scenario": value in SCENARIO_LABEL,
        }[info.field_name]:
            raise ValueError("不支援的行程條件")
        return value

    @field_validator("start_overrides")
    @classmethod
    def hours(cls, value):
        from datetime import time
        for day, clock in value.items():
            if day not in ("1", "2", "3", "4") or time.fromisoformat(clock).strftime("%H:%M") != clock:
                raise ValueError("出發時間格式錯誤")
        return value


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=800)
    brief: PlanBody = Field(default_factory=PlanBody)
    use_llm: bool = True


@router.post("/chat")
def chat(body: ChatBody):
    return turn(body.message, body.brief.model_dump(), use_llm=body.use_llm)


@router.get("/health")
def health() -> dict:
    return {"ok": True, "service": "trailguard", "routes": len(routes()), "llm_configured": configured()}


@router.get("/routes")
def list_routes() -> dict:
    return {"routes": [public_route(item) for item in routes()]}


@router.post("/plan")
def create_plan(body: PlanBody) -> dict:
    if body.route_id and route_by_id(body.route_id) is None:
        raise HTTPException(status_code=400, detail="找不到這條路線")
    try:
        return plan(PlanRequest(**body.model_dump()))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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
