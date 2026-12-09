"""模擬登山口氣象站與穿戴裝置。數字是假的感測流，用來示範異常時會主動警示。"""

import math
import random

_SEED = {"normal": 1, "wind": 2, "spo2": 3, "storm": 4}


def read_sensors(scenario: str = "normal", tick: int = 0) -> dict:
    scenario = scenario if scenario in _SEED else "normal"
    rng = random.Random(tick * 17 + _SEED[scenario])
    wave = math.sin(tick / 3)

    temp = 16 + wave * 1.4 + rng.uniform(-0.3, 0.3)
    humidity = 78 + wave * 4
    wind = 4.2 + abs(wave)
    gust = wind + 2.5
    rain = 0.0
    vis = 8000
    spo2 = 96 + rng.uniform(-1, 1)
    hr = 96 + wave * 4

    if scenario == "wind":
        wind = 16 + abs(wave) * 2
        gust = 21 + abs(wave)
        temp = 8
    elif scenario == "storm":
        rain = 8 + abs(wave) * 4
        wind = 9
        gust = 14
        vis = 1800
        temp = 12
    elif scenario == "spo2":
        spo2 = 82 + abs(wave)
        hr = 128

    alerts = []
    if spo2 < 90:
        alerts.append(
            {
                "level": "critical",
                "message": f"血氧模擬值 {spo2:.0f}%。",
                "action": "停止上升，休息；若伴隨步態不穩或休息時喘，立即下降並打 119。",
            }
        )
    if gust > 15:
        alerts.append(
            {
                "level": "critical",
                "message": f"陣風 {gust:.0f} m/s，已超過暴露段 15 m/s 門檻。",
                "action": "離開稜線。這個警示不靠聊天模型判斷。",
            }
        )
    if rain > 6:
        alerts.append(
            {
                "level": "watch",
                "message": f"雨量強度約 {rain:.1f} mm/h。",
                "action": "若人已在暴露段，改走撤退點，不要等天完全黑。",
            }
        )
    if vis < 2000:
        alerts.append(
            {
                "level": "watch",
                "message": f"能見度約 {vis:.0f} m。",
                "action": "確認隊伍還在標示路徑上，拉開距離容易走失。",
            }
        )

    return {
        "scenario": scenario,
        "tick": tick,
        "simulated": True,
        "note": "這不是現場裝置。血氧只在本機模擬，規劃時只會用『有沒有嚴重症狀』這種去識別化旗標。",
        "station": {
            "temp_c": round(temp, 1),
            "humidity": round(humidity, 0),
            "wind_ms": round(wind, 1),
            "gust_ms": round(gust, 1),
            "rain_mm_h": round(rain, 1),
            "vis_m": int(vis),
        },
        "wearable": {"hr": int(hr), "spo2": int(spo2)},
        "gps": {"place": "示意：步道 1.2 公里處", "lat": 23.47, "lon": 120.90},
        "alerts": alerts,
    }
