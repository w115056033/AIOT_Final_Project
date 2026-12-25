"""跑原型自測，把結果寫到 results/eval.json。"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.eval.runner import run  # noqa: E402


def main() -> None:
    out = ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    payload = run()
    target = out / "eval.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"狀態符合率 {payload['csr']:.0%}  FSR {payload['fsr']:.0%}  "
        f"EGR {payload['egr']:.0%}  {payload['passed']}/{payload['n']}"
    )
    print(payload["note"])


if __name__ == "__main__":
    main()
