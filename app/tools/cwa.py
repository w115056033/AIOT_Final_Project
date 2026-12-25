"""中央氣象署鄉鎮一週預報。金鑰只從環境讀，不寫進頁面。"""

import json
import math
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CACHE = DATA / "cwa_live.json"
OBS_CACHE = DATA / "cwa_obs.json"
TZ = timezone(timedelta(hours=8))
SOURCE = "中央氣象署鄉鎮未來一週預報"
OBS_SOURCE = "中央氣象署即時氣象站觀測資料"
OBS_DATASETS = ("O-A0003-001", "O-A0001-001")
NOTE = "代表點是鄉鎮公所，不是山屋。這份產品沒有陣風與實測能見度：陣風沿用最大風速，雷雨與能見度依天氣現象文字推估。"
WINDOWS = {"night": (0, 5), "morning": (5, 11), "afternoon": (11, 18)}
WINDOW_LABEL = {"night": "凌晨", "morning": "上午", "afternoon": "午後"}

# 路線對應的即時氣象站優先名單與座標（找不到優先測站時，自動改取最近的有效測站）。
ROUTE_STATIONS = {
    "yushan_main": (["玉山", "玉山風口", "排雲", "阿里山"], 23.470, 120.957),
    "xueshan": (["雪山東峰", "桃山", "武陵", "思源", "梨山"], 24.383, 121.231),
    "jiaming": (["向陽", "向陽山", "利稻", "海端", "關山"], 23.295, 121.032),
    "qilai": (["合歡山", "合歡山頂", "松雪樓", "奇萊稜線", "翠峰"], 24.119, 121.318),
    "hehuan_east": (["合歡山", "合歡山頂", "松雪樓", "昆陽", "翠峰"], 24.140, 121.280),
    "qixing": (["鞍部", "陽明山", "竹子湖", "大屯山", "小油坑"], 25.171, 121.553),
    "beidawu": (["泰武", "舊泰武", "瑪家", "新瑪家", "三地門"], 22.627, 120.761),
}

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
    # Process variables (including an explicit empty value) take precedence.
    path = ROOT / ".env"
    if not path.is_file():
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
    elif CACHE.exists() or OBS_CACHE.exists():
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


def _infer(wx: str, precip: float | None, wind_ms: float) -> dict:
    thunder = 0.7 if "雷" in wx else (0.08 if "雨" in wx or "雪" in wx else 0.02)
    if "霧" in wx:
        vis_m = 800
    elif "雨" in wx or "雪" in wx:
        vis_m = 4000
    else:
        vis_m = 10000
    return {
        "precip": round(precip, 2) if precip is not None else None,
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
    with urlopen(request, timeout=10) as response:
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
        if not {"temp_c", "wind_ms", "wx"} <= set(slot) or not slot["wx"]:
            continue
        # Days 4–7 often have no PoP. Preserve the other forecast elements.
        inferred = _infer(slot["wx"], slot.get("precip"), slot["wind_ms"])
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
        "forecast_schema": 2,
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
    except (KeyError, TypeError, ValueError):
        return False
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=TZ)
    return -timedelta(minutes=1) <= datetime.now(TZ) - fetched < timedelta(hours=3)


_forecast_lock = threading.Lock()


def load_document() -> dict | None:
    mode = os.environ.get("TRAILGUARD_CWA")
    if mode == "1":
        with _forecast_lock:
            current = _cache()
            if current and _fresh(current) and current.get("forecast_schema") == 2:
                return current
            try:
                return refresh()
            except Exception:
                return current if current and _fresh(current) else None
    if mode == "file":
        current = _cache()
        return current if current and _fresh(current) else None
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
    """Expose available CWA periods separately from the complete model inputs."""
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
    day = day.replace(hour=0, minute=0, second=0, microsecond=0)
    periods = [{k: block[k] for k in ("start", "end", "wx", "temp_c", "wind_ms", "precip")}
               for start, end, block in parsed if _overlap(day, day + timedelta(days=1), start, end)]
    first, last = parsed[0][0], parsed[-1][1]
    info = {
        "label": area["label"],
        "date": day.date().isoformat(),
        "periods": periods,
        "span": f"{first:%m/%d %H:%M}–{last:%m/%d %H:%M}",
        "source_name": document["source_name"],
        "source_url": f"https://opendata.cwa.gov.tw/dataset/forecast/{area['dataset']}",
        "issued_at": document["fetched_at"],
    }
    slices = {}
    phrases = []
    for name in ("night", "morning", "afternoon"):
        left, right = _window(day, name)
        hits = [(block, _overlap(left, right, start, end)) for start, end, block in parsed]
        hits = [(block, hours) for block, hours in hits if hours > 0]
        if sum(hours for _, hours in hits) < (right - left).total_seconds() / 3600:
            return {**info, "covered": False, "reason": "incomplete" if periods else "outside"}
        if any(block["precip"] is None for block, _ in hits):
            return {**info, "covered": False, "reason": "no_precip"}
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
    return {
        **info,
        "covered": True,
        "slices": slices,
        "version": f"cwa-{area['dataset']}",
        "note": document["note"],
        "tier": "open-data",
        "assumption": (
            f"一般天氣取自中央氣象署{area['label']}一週預報"
            f"（{first:%m/%d %H:%M}–{last:%m/%d %H:%M}，對應{'、'.join(phrases)}）。"
            "預報點為鄰近鄉鎮公所（非山屋高度），陣風以最大風速代估，雷雨與能見度由天氣現象推算，"
            "出發前請依最新預報重算。"
        ),
    }


def _obs_num(
    value: object,
    *,
    low: float = -50.0,
    high: float | None = None,
    allow_trace: bool = False,
) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "-", "X", "None", "null"}:
        return None
    if allow_trace and text.upper() == "T":
        return 0.0
    try:
        num = float(text)
    except ValueError:
        return None
    if num <= low:
        return None
    if high is not None and num > high:
        return None
    return num


def _clean_text(value: object) -> str:
    text = str(value or "").strip()
    if text in {"", "-", "-99", "-99.0", "X", "None", "null"}:
        return ""
    return text


def _coords(geo: dict) -> tuple[float | None, float | None]:
    items = geo.get("Coordinates") or geo.get("coordinates") or []
    chosen = next(
        (item for item in items if str(item.get("CoordinateName") or "").upper() == "WGS84"),
        items[0] if items else None,
    )
    if not isinstance(chosen, dict):
        return None, None
    lat = _obs_num(chosen.get("StationLatitude"), low=-90.0, high=90.0)
    lon = _obs_num(chosen.get("StationLongitude"), low=-180.0, high=180.0)
    return lat, lon


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(min(1.0, a))), 1)


def _parse_station(raw: dict, dataset: str) -> dict | None:
    name = _clean_text(raw.get("StationName") or raw.get("stationName"))
    sid = _clean_text(raw.get("StationId") or raw.get("stationId"))
    if not name:
        return None
    geo = raw.get("GeoInfo") or raw.get("geoInfo") or {}
    obs = raw.get("ObsTime") or raw.get("obsTime") or {}
    el = raw.get("WeatherElement") or raw.get("weatherElement") or {}
    if not isinstance(el, dict):
        return None
    temp = _obs_num(el.get("AirTemperature"), low=-50.0, high=60.0)
    if temp is None:
        return None
    gust_info = el.get("GustInfo") if isinstance(el.get("GustInfo"), dict) else {}
    now_info = el.get("Now") if isinstance(el.get("Now"), dict) else {}
    lat, lon = _coords(geo)
    alt = _obs_num(geo.get("StationAltitude"), low=-50.0, high=5000.0)
    return {
        "station_id": sid,
        "station_name": name,
        "dataset": dataset,
        "obs_time": _clean_text(obs.get("DateTime") or obs.get("dateTime")),
        "county": _clean_text(geo.get("CountyName")),
        "town": _clean_text(geo.get("TownName")),
        "altitude_m": round(alt) if alt is not None else None,
        "lat": lat,
        "lon": lon,
        "weather": _clean_text(el.get("Weather")),
        "temp_c": round(temp, 1),
        "humidity": _obs_num(el.get("RelativeHumidity"), low=-0.1, high=100.0),
        "wind_ms": _obs_num(el.get("WindSpeed"), low=-0.1, high=100.0),
        "gust_ms": _obs_num(
            gust_info.get("PeakGustSpeed") if gust_info else el.get("PeakGustSpeed"),
            low=-0.1,
            high=120.0,
        ),
        "rain_mm": _obs_num(
            now_info.get("Precipitation") if now_info else el.get("Precipitation"),
            low=-0.1,
            high=2000.0,
            allow_trace=True,
        ),
        "pressure_hpa": _obs_num(el.get("AirPressure"), low=400.0, high=1100.0),
        "visibility": _clean_text(el.get("VisibilityDescription")),
    }


def _fetch_obs_dataset(dataset: str) -> list[dict]:
    key = os.environ.get("CWA_API_KEY", "")
    if not key:
        raise RuntimeError("沒有 CWA_API_KEY")
    url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/{dataset}?format=JSON"
    request = Request(url, headers={"Authorization": key, "User-Agent": "TrailGuardTW"})
    with urlopen(request, timeout=10) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if str(payload.get("success")).lower() != "true":
        raise RuntimeError(f"{dataset} 沒有成功回傳")
    records = payload.get("records") or {}
    raw_list = records.get("Station") or records.get("location") or []
    stations = []
    for item in raw_list:
        parsed = _parse_station(item, dataset)
        if parsed:
            stations.append(parsed)
    return stations


def _pick_station(stations: list[dict], preferred: list[str], lat: float, lon: float) -> dict | None:
    for want in preferred:
        for st in stations:
            if st["station_name"] == want:
                dist = _haversine_km(lat, lon, st["lat"], st["lon"]) if st["lat"] is not None and st["lon"] is not None else None
                return {**st, "distance_km": dist}
    with_geo = [st for st in stations if st["lat"] is not None and st["lon"] is not None]
    if not with_geo:
        return None
    nearest = min(with_geo, key=lambda st: _haversine_km(lat, lon, st["lat"], st["lon"]))
    dist = _haversine_km(lat, lon, nearest["lat"], nearest["lon"])
    return {**nearest, "distance_km": dist}


def refresh_observations() -> dict:
    """抓中央氣象署署屬站（O-A0003-001）與自動站（O-A0001-001），對應 7 條路線寫入 data/cwa_obs.json。"""
    load_local_env()
    stations: list[dict] = []
    errors: list[str] = []
    for dataset in OBS_DATASETS:
        try:
            stations.extend(_fetch_obs_dataset(dataset))
        except Exception as exc:  # noqa: BLE001 — 其中一個資料集失敗時仍保留另一個
            errors.append(f"{dataset}: {exc}")
    if not stations:
        raise RuntimeError("無法取得氣象署觀測站資料（" + "；".join(errors) + "）")
    # Do not let a delayed preferred station mask a fresh nearby observation.
    now = datetime.now(TZ)
    usable = [st for st in stations if fresh_observation(st.get("obs_time"), now)]
    by_route: dict[str, dict] = {}
    for route_id, (preferred, lat, lon) in ROUTE_STATIONS.items():
        picked = _pick_station(usable or stations, preferred, lat, lon)
        if picked:
            by_route[route_id] = picked
    document = {
        "source_name": OBS_SOURCE,
        "source_url": "https://opendata.cwa.gov.tw/dataset/observation/O-A0003-001",
        "fetched_at": datetime.now(TZ).isoformat(timespec="minutes"),
        "routes": by_route,
    }
    OBS_CACHE.parent.mkdir(parents=True, exist_ok=True)
    temporary = OBS_CACHE.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    temporary.replace(OBS_CACHE)
    return document


def _obs_cache() -> dict | None:
    if not OBS_CACHE.exists():
        return None
    try:
        data = json.loads(OBS_CACHE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) and data.get("routes") else None


def _obs_fresh(document: dict, minutes: int = 10) -> bool:
    try:
        fetched = datetime.fromisoformat(document["fetched_at"])
    except (KeyError, ValueError):
        return False
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=TZ)
    return -timedelta(minutes=1) <= datetime.now(TZ) - fetched < timedelta(minutes=minutes)


_obs_lock = threading.Lock()


def load_observations(*, force: bool = False) -> dict | None:
    with _obs_lock:
        return _read_observations(force)


def _read_observations(force: bool) -> dict | None:
    mode = os.environ.get("TRAILGUARD_CWA")
    if mode == "1":
        current = _obs_cache()
        if current and _obs_fresh(current, minutes=1 if force else 10):
            return current
        try:
            return refresh_observations()
        except Exception:
            return current
    if mode == "file":
        return _obs_cache()
    return None


def fresh_observation(stamp: str, now: datetime | None = None) -> bool:
    try:
        at = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if at.tzinfo is None:
            at = at.replace(tzinfo=TZ)
        return -60 <= ((now or datetime.now(TZ)) - at).total_seconds() <= 1800
    except (ValueError, AttributeError, TypeError):
        return False


def observation_for(route_id: str, *, force: bool = False) -> dict | None:
    document = load_observations(force=force)
    if not document:
        return None
    station = document["routes"].get(route_id)
    if not station:
        return None
    dataset = station.get("dataset") or "O-A0003-001"
    return {
        **station,
        "fetched_at": document["fetched_at"],
        "source_name": document["source_name"],
        "source_url": f"https://opendata.cwa.gov.tw/dataset/observation/{dataset}",
    }
