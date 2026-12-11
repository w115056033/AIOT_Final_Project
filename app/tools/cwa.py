"""中央氣象署鄉鎮一週預報。金鑰只從環境讀，不寫進頁面。"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CACHE = DATA / "cwa_live.json"
TZ = timezone(timedelta(hours=8))
SOURCE = "中央氣象署鄉鎮未來一週預報"
NOTE = "代表點是鄉鎮公所，不是山屋。這份產品沒有陣風與實測能見度：陣風沿用最大風速，雷雨與能見度依天氣現象文字推估。"
WINDOWS = {"night": (0, 5), "morning": (5, 11), "afternoon": (11, 18)}
WINDOW_LABEL = {"night": "凌晨", "morning": "上午", "afternoon": "午後"}

# 一週、逐 12 小時的鄉鎮檔。F-D0047-091 只有縣市，山徑要對到鄰近公所。
REGIONS = {
    "yushan": ("F-D0047-023", "信義鄉", "南投縣信義鄉公所（玉山鄰近）"),
    "xueshan": ("F-D0047-075", "和平區", "臺中市和平區公所（雪山鄰近）"),
    "jiaming": ("F-D0047-039", "海端鄉", "臺東縣海端鄉公所（嘉明湖鄰近）"),
    "qilai": ("F-D0047-043", "秀林鄉", "花蓮縣秀林鄉公所（奇萊鄰近）"),
    "hehuan": ("F-D0047-023", "仁愛鄉", "南投縣仁愛鄉公所（合歡鄰近）"),
    "qixing": ("F-D0047-063", "北投區", "臺北市北投區公所（七星山鄰近）"),
    "beidawu": ("F-D0047-035", "泰武鄉", "屏東縣泰武鄉公所（北大武鄰近）"),
}


def load_local_env() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def enable_live() -> None:
    """有金鑰就現抓；靜態網站只有快取檔時改讀檔。"""
    if os.environ.get("CWA_API_KEY"):
        os.environ["TRAILGUARD_CWA"] = "1"
    elif CACHE.exists():
        os.environ["TRAILGUARD_CWA"] = "file"


def _num(value: str) -> float | None:
    text = str(value).strip().replace(" ", "")
    if text in {"", "-", "None", "null"}:
        return None
    for token in (">=", "<=", ">", "<"):
        text = text.replace(token, "")
    try:
        return float(text)
    except ValueError:
        return None


def _infer(wx: str, precip: float, wind_ms: float) -> dict:
    thunder = 0.7 if "雷" in wx else (0.08 if "雨" in wx or "雪" in wx else 0.02)
    if "霧" in wx:
        vis_m = 800
    elif "雨" in wx or "雪" in wx:
        vis_m = 4000
    else:
        vis_m = 10000
    return {
        "precip": round(precip, 2),
        "thunder": thunder,
        "wind_ms": wind_ms,
        "gust_ms": wind_ms,
        "vis_m": vis_m,
        "wx": wx,
    }


def _fetch_town(dataset: str, town: str) -> list[dict]:
    key = os.environ.get("CWA_API_KEY", "")
    if not key:
        raise RuntimeError("沒有 CWA_API_KEY")
    query = urlencode(
        {
            "format": "JSON",
            "LocationName": town,
            "ElementName": "平均溫度,風速,12小時降雨機率,天氣現象",
        }
    )
    url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/{dataset}?{query}"
    request = Request(url, headers={"Authorization": key, "User-Agent": "TrailGuardTW"})
    with urlopen(request, timeout=40) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if str(payload.get("success")).lower() != "true":
        raise RuntimeError(f"{dataset} 沒有成功回傳")
    locations = payload["records"]["Locations"][0]["Location"]
    chosen = next((item for item in locations if item.get("LocationName") == town), None)
    if chosen is None:
        raise RuntimeError(f"{dataset} 找不到 {town}")
    elements = {item["ElementName"]: item.get("Time") or [] for item in chosen["WeatherElement"]}
    by_start: dict[str, dict] = {}
    for item in elements.get("平均溫度", []):
        slot = by_start.setdefault(item["StartTime"], {"start": item["StartTime"], "end": item["EndTime"]})
        value = _num(item["ElementValue"][0]["Temperature"])
        if value is not None:
            slot["temp_c"] = value
    for item in elements.get("風速", []):
        slot = by_start.setdefault(item["StartTime"], {"start": item["StartTime"], "end": item["EndTime"]})
        value = _num(item["ElementValue"][0]["WindSpeed"])
        if value is not None:
            slot["wind_ms"] = value
    for item in elements.get("12小時降雨機率", []):
        slot = by_start.setdefault(item["StartTime"], {"start": item["StartTime"], "end": item["EndTime"]})
        value = _num(item["ElementValue"][0]["ProbabilityOfPrecipitation"])
        if value is not None:
            slot["precip"] = value / 100
    for item in elements.get("天氣現象", []):
        slot = by_start.setdefault(item["StartTime"], {"start": item["StartTime"], "end": item["EndTime"]})
        slot["wx"] = item["ElementValue"][0].get("Weather") or ""
    blocks = []
    for slot in by_start.values():
        if not {"temp_c", "wind_ms", "precip", "wx"} <= set(slot):
            continue
        inferred = _infer(slot["wx"], slot["precip"], slot["wind_ms"])
        inferred["temp_c"] = slot["temp_c"]
        inferred["start"] = slot["start"]
        inferred["end"] = slot["end"]
        blocks.append(inferred)
    blocks.sort(key=lambda item: item["start"])
    if not blocks:
        raise RuntimeError(f"{town} 沒有可用的預報時段")
    return blocks


def refresh() -> dict:
    """抓七個鄰近公所，寫進 data/cwa_live.json。失敗時保留舊檔。"""
    load_local_env()
    regions = {}
    for region, (dataset, town, label) in REGIONS.items():
        regions[region] = {
            "dataset": dataset,
            "town": town,
            "label": label,
            "blocks": _fetch_town(dataset, town),
        }
    document = {
        "source_name": SOURCE,
        "source_url": "https://opendata.cwa.gov.tw/dataset/forecast/F-D0047-063",
        "fetched_at": datetime.now(TZ).isoformat(timespec="minutes"),
        "note": NOTE,
        "regions": regions,
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    temporary = CACHE.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    temporary.replace(CACHE)
    return document


def _cache() -> dict | None:
    if not CACHE.exists():
        return None
    try:
        data = json.loads(CACHE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) and data.get("regions") else None


def _fresh(document: dict) -> bool:
    try:
        fetched = datetime.fromisoformat(document["fetched_at"])
    except (KeyError, ValueError):
        return False
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=TZ)
    return datetime.now(TZ) - fetched < timedelta(hours=3)


def load_document() -> dict | None:
    mode = os.environ.get("TRAILGUARD_CWA")
    if mode == "1":
        current = _cache()
        if current and _fresh(current):
            return current
        try:
            return refresh()
        except Exception:
            return current
    if mode == "file":
        return _cache()
    return None


def _window(day: datetime, name: str) -> tuple[datetime, datetime]:
    start_hour, end_hour = WINDOWS[name]
    start = day.replace(hour=start_hour, minute=0, second=0, microsecond=0)
    end = day.replace(hour=end_hour, minute=0, second=0, microsecond=0)
    return start, end


def _overlap(left: datetime, right: datetime, start: datetime, end: datetime) -> float:
    begin = max(left, start)
    finish = min(right, end)
    return max(0.0, (finish - begin).total_seconds() / 3600)


def forecast_for(region: str, start_date: str | None) -> dict | None:
    """晴穩且日期落在預報裡才回傳。否則回 None，呼叫端繼續用情境快照。"""
    document = load_document()
    if not document or region not in document["regions"]:
        return None
    area = document["regions"][region]
    try:
        day = datetime.fromisoformat(start_date).replace(tzinfo=TZ) if start_date else datetime.now(TZ)
    except ValueError:
        return None
    parsed = []
    for block in area["blocks"]:
        parsed.append(
            (
                datetime.fromisoformat(block["start"]),
                datetime.fromisoformat(block["end"]),
                block,
            )
        )
    if not parsed:
        return None
    slices = {}
    phrases = []
    for name in ("night", "morning", "afternoon"):
        left, right = _window(day, name)
        hits = [(block, _overlap(left, right, start, end)) for start, end, block in parsed]
        hits = [(block, hours) for block, hours in hits if hours > 0]
        if not hits:
            span = f"{parsed[0][0]:%m/%d %H:%M}–{parsed[-1][1]:%m/%d %H:%M}"
            return {
                "covered": False,
                "span": span,
                "source_name": document["source_name"],
            }
        precip = max(block["precip"] for block, _ in hits)
        thunder = max(block["thunder"] for block, _ in hits)
        wind_ms = max(block["wind_ms"] for block, _ in hits)
        vis_m = min(block["vis_m"] for block, _ in hits)
        main = max(hits, key=lambda item: item[1])[0]
        slices[name] = {
            "precip": precip,
            "thunder": thunder,
            "wind_ms": wind_ms,
            "gust_ms": wind_ms,
            "vis_m": vis_m,
            "temp_c": main["temp_c"],
        }
        phrases.append(WINDOW_LABEL[name] + main["wx"])
    first, last = parsed[0][0], parsed[-1][1]
    return {
        "covered": True,
        "label": area["label"],
        "slices": slices,
        "source_name": document["source_name"],
        "source_url": f"https://opendata.cwa.gov.tw/dataset/forecast/{area['dataset']}",
        "issued_at": document["fetched_at"],
        "version": f"cwa-{area['dataset']}",
        "note": document["note"],
        "tier": "open-data",
        "assumption": (
            f"一般天氣用的是中央氣象署{area['label']}這一週的預報"
            f"（{first:%m/%d %H:%M} 到 {last:%m/%d %H:%M}，這次對到{'、'.join(phrases)}）。"
            "地點是鄉鎮公所，不是山屋。沒有單獨的陣風，先用最大風速；雷雨和能見度是照天氣描述估的。"
            "預報更新後要再算一次。"
        ),
    }
