"""山區氣象觀測與異常警示。預設串接中央氣象署即時測站，亦可切換模擬測試警戒畫面。"""

import math
import random
from datetime import datetime, timedelta, timezone

from app.data_store import route_by_id, routes
from app.tools.cwa import forecast_for, observation_for, fresh_observation
from app.tools.weather import slice_for_clock

TZ = timezone(timedelta(hours=8))
_SIM_SCENARIOS = {"wind": 2, "spo2": 3, "storm": 4}


def _obs_alerts(obs: dict) -> list[dict]:
    alerts: list[dict] = []
    name = obs["station_name"]
    peak = obs["gust_ms"] if obs["gust_ms"] is not None else obs["wind_ms"]
    if peak is not None and peak > 15:
        alerts.append(
            {
                "level": "critical",
                "message": f"{name}測站實測風速／陣風達 {peak:.1f} m/s，超過 15 m/s 警戒門檻。",
                "action": "稜線暴露段風勢強勁，建議延後出發或盡速下撤至避風處。",
            }
        )
    weather = obs.get("weather") or ""
    if "雷" in weather:
        alerts.append(
            {
                "level": "critical",
                "message": f"{name}測站目前觀測到「{weather}」。",
                "action": "雷雨期間請勿停留在稜線或開闊高處，盡速往低海拔或山屋撤離。",
            }
        )
    rain = obs.get("rain_mm")
    if rain is not None and rain >= 40:
        alerts.append(
            {
                "level": "critical",
                "message": f"今日累積雨量已達 {rain:.1f} mm。",
                "action": "步道易積水濕滑並有落石風險，建議改期或提前撤退。",
            }
        )
    elif rain is not None and rain >= 15:
        alerts.append(
            {
                "level": "watch",
                "message": f"今日累積雨量達 {rain:.1f} mm。",
                "action": "路面濕滑、行進時間可能拉長，請穿妥雨具並留意折返時間。",
            }
        )
    temp = obs.get("temp_c")
    if temp is not None and temp <= 0:
        alerts.append(
            {
                "level": "critical",
                "message": f"測站氣溫 {temp:.1f}°C，已低於冰點。",
                "action": "步道可能有結冰與失溫風險，非雪季裝備切勿強行上山。",
            }
        )
    elif temp is not None and temp <= 5:
        alerts.append(
            {
                "level": "watch",
                "message": f"測站氣溫 {temp:.1f}°C，高山體感溫度偏低。",
                "action": "請備妥中層保暖、防風外套、手套與毛帽，停休時留意失溫。",
            }
        )
    if "霧" in weather:
        alerts.append(
            {
                "level": "watch",
                "message": f"{name}測站回報「{weather}」，能見度偏低。",
                "action": "請隨時核對離線地圖並保持隊伍間距，避免偏離步道。",
            }
        )
    return alerts


def _forecast_fallback(route: dict) -> dict | None:
    now = datetime.now(TZ)
    live = forecast_for(route["region"], now.date().isoformat())
    if not live or not live.get("covered"):
        return None
    win = slice_for_clock(now.hour * 60 + now.minute)
    sl = live["slices"][win]
    alerts: list[dict] = []
    if sl["gust_ms"] > 15:
        alerts.append(
            {
                "level": "critical",
                "message": f"預報風速達 {sl['gust_ms']:.1f} m/s，超過 15 m/s 門檻。",
                "action": "稜線暴露段風勢強勁，建議調整行程或改期。",
            }
        )
    if sl["thunder"] >= 0.4:
        alerts.append(
            {
                "level": "watch",
                "message": "該時段有雷雨機率，山區天氣變化快。",
                "action": "請避開午後稜線，提早確認折返點。",
            }
        )
    if sl["temp_c"] <= 5:
        alerts.append(
            {
                "level": "watch",
                "message": f"預報氣溫 {sl['temp_c']:.1f}°C，高海拔地區更冷。",
                "action": "請備妥保暖與防風裝備。",
            }
        )
    return {
        "route_id": route["id"],
        "route_name": route["name"],
        "scenario": "live",
        "simulated": False,
        "source_kind": "cwa_forecast",
        "station_meta": {
            "station_name": live["label"],
            "station_id": live["version"],
            "dataset": live["version"].removeprefix("cwa-"),
            "altitude_m": None,
            "county": "",
            "town": "",
            "distance_km": None,
            "obs_time": live["issued_at"],
            "fetched_at": live["issued_at"],
            "source_name": live["source_name"],
            "source_url": live["source_url"],
        },
        "station": {
            "temp_c": sl["temp_c"],
            "humidity": None,
            "wind_ms": sl["wind_ms"],
            "gust_ms": sl["gust_ms"],
            "rain_mm": None,
            "precip_prob": round(sl["precip"] * 100),
            "pressure_hpa": None,
            "visibility": f"約 {sl['vis_m'] / 1000:.1f} km（依天氣描述推估）",
            "weather": "",
        },
        "wearable": None,
        "alerts": alerts,
        "note": "暫無即時測站觀測，改顯示中央氣象署鄰近鄉鎮公所的當日預報資料。",
    }


def _simulate(route: dict, scenario: str, tick: int) -> dict:
    rng = random.Random(tick * 17 + _SIM_SCENARIOS[scenario])
    wave = math.sin(tick / 3)
    temp = 14.0 + wave * 1.2 + rng.uniform(-0.3, 0.3)
    humidity = 78 + wave * 4
    wind = 4.5 + abs(wave)
    gust = wind + 2.5
    rain = 0.0
    vis = 8000
    spo2 = 96 + rng.uniform(-1, 1)
    hr = 94 + wave * 4
    weather = "多雲"

    if scenario == "wind":
        wind = 16.0 + abs(wave) * 2
        gust = 21.0 + abs(wave)
        temp = 6.5
        weather = "多雲強風"
    elif scenario == "storm":
        rain = 18.0 + abs(wave) * 6
        wind = 9.0
        gust = 14.0
        vis = 1200
        temp = 10.5
        weather = "陰有陣雨"
    elif scenario == "spo2":
        spo2 = 82.0 + abs(wave)
        hr = 128

    alerts: list[dict] = []
    if spo2 < 90:
        alerts.append(
            {
                "level": "critical",
                "message": f"模擬血氧降至 {spo2:.0f}%（心率 {int(hr)} bpm）。",
                "action": "請立即停止上升並原地休息觀察；若合併步態不穩或休息時喘，馬上下降高度並撥打 119。",
            }
        )
    if gust > 15:
        alerts.append(
            {
                "level": "critical",
                "message": f"模擬陣風達 {gust:.1f} m/s，超過 15 m/s 警戒門檻。",
                "action": "請盡速離開暴露稜線，改至避風處或提前下撤。",
            }
        )
    if rain >= 15:
        alerts.append(
            {
                "level": "watch",
                "message": f"模擬降雨達 {rain:.1f} mm。",
                "action": "若人已在暴露段，請改走撤退點，避免摸黑行進。",
            }
        )
    if vis < 2000:
        alerts.append(
            {
                "level": "watch",
                "message": f"模擬能見度約 {vis} m。",
                "action": "請隨時對照離線地圖並確認隊伍間距，避免偏離步道。",
            }
        )

    return {
        "route_id": route["id"],
        "route_name": route["name"],
        "scenario": scenario,
        "tick": tick,
        "simulated": True,
        "source_kind": "simulation",
        "station_meta": {
            "station_name": f"{route['name']}（異常警示模擬）",
            "station_id": "SIM",
            "dataset": "simulation",
            "altitude_m": route["max_alt_m"],
            "county": "",
            "town": "",
            "distance_km": 0.0,
            "obs_time": datetime.now(TZ).isoformat(timespec="minutes"),
            "fetched_at": datetime.now(TZ).isoformat(timespec="minutes"),
            "source_name": "模擬異常警示測試",
            "source_url": "",
        },
        "station": {
            "temp_c": round(temp, 1),
            "humidity": round(humidity),
            "wind_ms": round(wind, 1),
            "gust_ms": round(gust, 1),
            "rain_mm": round(rain, 1),
            "precip_prob": None,
            "pressure_hpa": None,
            "visibility": f"約 {vis / 1000:.1f} km",
            "weather": weather,
        },
        "wearable": {"hr": int(hr), "spo2": int(spo2)} if scenario == "spo2" else None,
        "alerts": alerts,
        "note": "目前為異常警示模擬模式，用來測試超過警戒門檻時的提醒畫面，並非即時測站讀數。",
    }


def read_sensors(
    scenario: str = "live",
    tick: int = 0,
    route_id: str = "yushan_main",
    force: bool = False,
) -> dict:
    route = route_by_id(route_id) or routes()[0]
    if scenario in _SIM_SCENARIOS:
        return _simulate(route, scenario, tick)

    obs = observation_for(route["id"], force=force)
    if obs:
        if not fresh_observation(obs.get("obs_time")):
            return {"route_id": route["id"], "route_name": route["name"], "scenario": "live",
                    "source_kind": "unavailable", "simulated": False, "station": None,
                    "station_meta": None, "wearable": None, "alerts": [],
                    "note": f"測站時間無效或超過 30 分鐘（{obs.get('obs_time') or '缺少時間'}），暫停即時判斷。"}
        return {
            "route_id": route["id"],
            "route_name": route["name"],
            "scenario": "live",
            "simulated": False,
            "source_kind": "cwa_obs",
            "station_meta": {
                "station_name": obs["station_name"],
                "station_id": obs["station_id"],
                "dataset": obs["dataset"],
                "altitude_m": obs["altitude_m"],
                "county": obs["county"],
                "town": obs["town"],
                "distance_km": obs["distance_km"],
                "obs_time": obs["obs_time"],
                "fetched_at": obs["fetched_at"],
                "source_name": obs["source_name"],
                "source_url": obs["source_url"],
            },
            "station": {
                "temp_c": obs["temp_c"],
                "humidity": round(obs["humidity"]) if obs["humidity"] is not None else None,
                "wind_ms": round(obs["wind_ms"], 1) if obs["wind_ms"] is not None else None,
                "gust_ms": round(obs["gust_ms"], 1) if obs["gust_ms"] is not None else None,
                "rain_mm": round(obs["rain_mm"], 1) if obs["rain_mm"] is not None else None,
                "precip_prob": None,
                "pressure_hpa": round(obs["pressure_hpa"], 1) if obs["pressure_hpa"] is not None else None,
                "visibility": (obs["visibility"] + " km") if obs["visibility"] else "",
                "weather": obs["weather"],
            },
            "wearable": None,
            "alerts": _obs_alerts(obs),
            "note": (
                f"資料取自中央氣象署{obs['station_name']}測站，"
                "山區局部天候變化快速，實際行進仍請依現場狀況判斷。"
            ),
        }

    fallback = _forecast_fallback(route)
    if fallback:
        return fallback

    return {
        "route_id": route["id"],
        "route_name": route["name"],
        "scenario": "live",
        "simulated": False,
        "source_kind": "unavailable",
        "station_meta": None,
        "station": None,
        "wearable": None,
        "alerts": [],
        "note": "目前無法取得中央氣象署即時測站資料，請確認伺服器已設定 CWA_API_KEY，或稍後按「更新資料」重試。",
    }
