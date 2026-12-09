"""行程請求。這裡不用 Pydantic，瀏覽器裡的同一套引擎才載得動。"""

from dataclasses import dataclass, field


@dataclass
class PlanRequest:
    query: str = ""
    route_id: str | None = None
    start_date: str | None = None
    fitness: str | None = None
    party_size: int | None = None
    load_kg: float | None = None
    prior_ams: bool | None = None
    symptoms: list[str] = field(default_factory=list)
    has_permit: bool | None = None
    has_hut: bool | None = None
    gear: list[str] | None = None
    scenario: str = "normal"
    start_overrides: dict[str, str] = field(default_factory=dict)
    seed: int = 42
