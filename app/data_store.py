"""讀取版本化的本地快照。沒有快照就拒絕計算，不用空值冒充資料。"""

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

HIKING_VERSION = "tobler-v1.2"
WEIGHT_VERSION = "w-v0.1"
# 尚未經專家訪談校準。調整後必須重跑回歸測試。
RISK_WEIGHTS = {
    "terrain": 0.22,
    "weather": 0.24,
    "exposure": 0.20,
    "navigation": 0.18,
    "party": 0.16,
}


def _load(name: str) -> dict:
    yaml_path = DATA / name
    json_path = DATA / f"{Path(name).stem}.json"
    if yaml_path.exists():
        import yaml

        with yaml_path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    elif json_path.exists():
        data = json.loads(json_path.read_text(encoding="utf-8"))
    else:
        raise RuntimeError(f"找不到快照 {name}")
    if not isinstance(data, dict):
        raise RuntimeError(f"{name} 不是有效的快照")
    return data


@lru_cache(maxsize=1)
def routes_doc() -> dict:
    return _load("routes.yaml")


@lru_cache(maxsize=1)
def weather_doc() -> dict:
    return _load("weather.yaml")


@lru_cache(maxsize=1)
def knowledge_doc() -> dict:
    return _load("knowledge.yaml")


def routes() -> list[dict]:
    return list(routes_doc()["routes"])


def route_by_id(route_id: str) -> dict | None:
    for route in routes():
        if route["id"] == route_id:
            return route
    return None


def public_route(route: dict) -> dict:
    return {
        "id": route["id"],
        "name": route["name"],
        "park": route["park"],
        "grade_label": route["grade_label"],
        "max_alt_m": route["max_alt_m"],
        "permit_required": route["permit_required"],
        "hut_required": route["hut_required"],
        "hut_name": route.get("hut_name") or "",
        "summary": route["summary"],
        "days": len(route["days"]),
    }
