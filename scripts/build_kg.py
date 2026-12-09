"""把每條路線的時序圖譜寫成 JSON。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data_store import routes, routes_doc  # noqa: E402
from app.knowledge.kg import build_graph  # noqa: E402


def main() -> None:
    out = ROOT / "data" / "kg"
    out.mkdir(parents=True, exist_ok=True)
    graphs = [build_graph(route, "normal", routes_doc()["retrieved_at"]) for route in routes()]
    target = out / "graph.json"
    target.write_text(json.dumps(graphs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {target} ({len(graphs)} graphs)")


if __name__ == "__main__":
    main()
