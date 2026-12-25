"""把網站與分析引擎組成 GitHub Pages 能直接開的靜態目錄。"""

import json
import os
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"


def main() -> None:
    import sys

    sys.path.insert(0, str(ROOT))
    from app.tools.cwa import load_local_env, refresh, refresh_observations

    load_local_env()
    if os.environ.get("CWA_API_KEY"):
        try:
            refresh()
        except Exception as exc:  # noqa: BLE001 — 氣象署暫時失敗時仍用既有快取或快照完成部署
            print(f"warn: CWA forecast refresh skipped ({exc})", file=sys.stderr)
        try:
            refresh_observations()
        except Exception as exc:  # noqa: BLE001 — 測站觀測暫時失敗時不中斷部署
            print(f"warn: CWA observation refresh skipped ({exc})", file=sys.stderr)
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    (SITE / "static").mkdir()
    shutil.copy(ROOT / "web" / "agents.js", SITE / "static" / "agents.js")
    for name in ("index.html", "app.js", "styles.css"):
        shutil.copy(ROOT / "web" / name, SITE / name)
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    files: list[str] = []
    for path in sorted((ROOT / "app").rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix not in {".py", ".md"}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        dest = SITE / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, dest)
        files.append(rel)

    (SITE / "data").mkdir()
    for stem in ("routes", "weather", "knowledge"):
        raw = yaml.safe_load((ROOT / "data" / f"{stem}.yaml").read_text(encoding="utf-8"))
        rel = f"data/{stem}.json"
        (SITE / rel).write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        files.append(rel)
    for extra in ("cwa_live.json", "cwa_obs.json"):
        live = ROOT / "data" / extra
        if live.exists():
            rel = f"data/{extra}"
            shutil.copy(live, SITE / rel)
            files.append(rel)

    (SITE / "files.json").write_text(json.dumps(files, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {SITE} ({len(files)} engine files)")


if __name__ == "__main__":
    main()
