"""檢查路線快照並寫出可重現的目錄。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data_store import public_route, routes, routes_doc  # noqa: E402


def main() -> None:
    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    payload = {"version": routes_doc()["version"], "routes": [public_route(item) for item in routes()]}
    target = out / "catalog.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {target} ({len(payload['routes'])} routes)")


if __name__ == "__main__":
    main()
