"""三個候選：安全、平衡、進取。硬約束不滿足就是不可行，不是扣分。"""

from app.tools.weather import slice_for_clock, window_block, window_score

MODES = {
    "safe": {
        "label": "安全",
        "mult": 1.20,
        "shift": -30,
        "skip_optional": False,
        "fit": "第一次上高山，或身體、天氣還不踏實",
        "buffer": "在保守步程上再多留 20% 緩衝，撤退時間也抓得最寬鬆",
    },
    "balanced": {
        "label": "平衡",
        "mult": 1.00,
        "shift": 0,
        "skip_optional": False,
        "fit": "有基本體力，登頂看當天狀況",
        "buffer": "以保守步程（P90）排定行程",
    },
    "bold": {
        "label": "進取",
        "mult": 0.90,
        "shift": 20,
        "skip_optional": False,
        "fit": "熟這條路，而且天氣很穩",
        "buffer": "略為壓縮緩衝（保守步程的 90%，不低於一般步程）",
    },
}


def _hhmm(minutes: float) -> str:
    total = int(round(minutes))
    day_note = ""
    if total >= 24 * 60:
        day_note = "次日 "
        total -= 24 * 60
    hour, minute = divmod(total, 60)
    return f"{day_note}{hour:02d}:{minute:02d}"


def _parse(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _planned(p50: float, p90: float, mode: str) -> float:
    if mode == "bold":
        return max(p50, p90 * 0.90)
    if mode == "safe":
        return p90 * 1.20
    return p90


def build_candidate(
    route: dict,
    times: dict[str, dict],
    weather: dict,
    mode: str,
    start_overrides: dict[str, str],
    drop_optional: bool,
) -> dict:
    spec = MODES[mode]
    blocks: list[str] = []
    notes: list[str] = []
    days_out = []
    used_ids: list[str] = []
    summit_kept = False
    risk_rows_clock: list[tuple[str, str, float]] = []

    for day in route["days"]:
        segments = [seg for seg in route["segments"] if seg["day"] == day["day"]]
        if drop_optional:
            segments = [seg for seg in segments if not seg.get("optional")]
        start_text = start_overrides.get(str(day["day"])) or day["start"]
        clock = max(0, _parse(start_text) + spec["shift"])
        deadline = _parse(day["deadline"])
        rows = []
        if not segments:
            days_out.append(
                {
                    "day": day["day"],
                    "title": day["title"] + "（不登頂，留在山屋）",
                    "start": _hhmm(clock),
                    "deadline": day["deadline"],
                    "end": _hhmm(clock),
                    "slack_min": int(round(deadline - clock)),
                    "segments": [],
                    "note": "這一天不登頂，先看身體和天氣。",
                }
            )
            continue
        for seg in segments:
            info = times[seg["id"]]
            minutes = _planned(info["p50_min"], info["p90_min"], mode)
            sl = weather["slices"][slice_for_clock(clock)]
            window_reasons = window_block(sl, seg["exposure"], seg["navigation"])
            arrive = clock + minutes
            late = arrive > deadline
            turnaround = deadline - minutes
            if window_reasons:
                blocks.append(f"{seg['name']}：" + "；".join(window_reasons))
            if late:
                blocks.append(
                    f"第 {day['day']} 天走到「{seg['name']}」預計 {_hhmm(arrive)}，超過最晚 {_hhmm(deadline)}"
                )
            if seg.get("role") == "summit" and not drop_optional:
                summit_kept = True
            row = {
                "id": seg["id"],
                "name": seg["name"],
                "distance_km": seg["distance_km"],
                "ascent_m": seg["ascent_m"],
                "descent_m": seg["descent_m"],
                "p50_min": round(info["p50_min"]),
                "p90_min": round(info["p90_min"]),
                "plan_min": round(minutes),
                "depart": _hhmm(clock),
                "arrive": _hhmm(arrive),
                "window": slice_for_clock(clock),
                "window_score": window_score(sl),
                "window_ok": not window_reasons and not late,
                "window_notes": window_reasons,
                "turnaround": _hhmm(turnaround),
                "retreat": seg["retreat"],
                "water": seg["water"],
                "exposure": seg["exposure"],
                "start_alt_m": seg["start_alt_m"],
                "end_alt_m": seg["end_alt_m"],
                "lat": seg["lat"],
                "lon": seg["lon"],
            }
            rows.append(row)
            used_ids.append(seg["id"])
            risk_rows_clock.append((seg["id"], slice_for_clock(clock), minutes))
            clock = arrive
        end_late = clock > deadline
        if end_late and f"第 {day['day']} 天" not in " ".join(blocks):
            blocks.append(f"第 {day['day']} 天結束於 {_hhmm(clock)}，晚於 {day['deadline']}")
        days_out.append(
            {
                "day": day["day"],
                "title": day["title"],
                "start": _hhmm(max(0, _parse(start_text) + spec["shift"])),
                "deadline": day["deadline"],
                "end": _hhmm(clock),
                "slack_min": int(round(deadline - clock)),
                "segments": rows,
                "note": "",
            }
        )

    feasible = not blocks
    if drop_optional and feasible:
        notes.append("安全方案已調整為不登頂，保留較充裕的時間與體力。")
    return {
        "id": mode,
        "name": spec["label"],
        "buffer": spec["buffer"],
        "fit": spec["fit"],
        "feasible": feasible,
        "summit": summit_kept and feasible,
        "dropped_summit": drop_optional,
        "blocks": blocks,
        "notes": notes,
        "days": days_out,
        # Minutes since midnight on departure day; keep any rollover past midnight.
        "finish_min": (days_out[-1]["day"] - 1) * 1440 + round(clock),
        "segment_ids": used_ids,
        "clocks": [{"id": item[0], "window": item[1], "minutes": item[2]} for item in risk_rows_clock],
    }


def choose_three(
    route: dict,
    times: dict[str, dict],
    weather: dict,
    start_overrides: dict[str, str],
    force_safe_drop: bool,
) -> list[dict]:
    safe = build_candidate(route, times, weather, "safe", start_overrides, force_safe_drop)
    if not safe["feasible"] and any(seg.get("optional") for seg in route["segments"]):
        revised = build_candidate(route, times, weather, "safe", start_overrides, True)
        revised["notes"] = ["原安全方案受限於時間或天候，已改為不登頂方案重新檢核。"] + revised["notes"]
        safe = revised
    balanced = build_candidate(route, times, weather, "balanced", start_overrides, False)
    bold = build_candidate(route, times, weather, "bold", start_overrides, False)
    return [safe, balanced, bold]
