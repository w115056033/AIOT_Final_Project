"""缺槽時一次只問一個。順序固定，避免把許可和經驗一起丟給使用者。"""

from app.data_store import public_route, routes


def _options_routes() -> list[dict]:
    return [{"id": item["id"], "label": item["name"]} for item in map(public_route, routes())]


def next_question(brief: dict, route: dict | None) -> dict | None:
    if not brief.get("route_id") or route is None:
        return {
            "slot": "route_id",
            "text": "你想走哪一條路線？先選路線，我才知道要查許可、山屋和海拔。",
            "options": _options_routes(),
        }
    if not brief.get("start_date"):
        return {
            "slot": "start_date",
            "text": "預計哪一天出發？沒有日期就無法對上天氣窗與許可。",
            "input": "date",
        }
    if not brief.get("fitness"):
        return {
            "slot": "fitness",
            "text": "這次隊伍的高山經驗最接近哪一種？",
            "options": [
                {"id": "novice", "label": "新手，第一次或很少"},
                {"id": "intermediate", "label": "半經驗，一年幾次"},
                {"id": "experienced", "label": "有經驗，熟百岳行程"},
                {"id": "leader", "label": "領隊，要做行前說明"},
            ],
        }
    if route["permit_required"] and brief.get("has_permit") is None:
        return {
            "slot": "has_permit",
            "text": f"{route['name']}需要入園許可。這次拿到了嗎？",
            "options": [
                {"id": "yes", "label": "已經取得"},
                {"id": "no", "label": "還沒有"},
            ],
        }
    if route["hut_required"] and brief.get("has_hut") is None:
        hut = route.get("hut_name") or "山屋"
        return {
            "slot": "has_hut",
            "text": f"{hut}的床位中籤了嗎？沒有床位就不能把過夜行程排成可行。",
            "options": [
                {"id": "yes", "label": "已有床位"},
                {"id": "no", "label": "沒有床位"},
            ],
        }
    if route["max_alt_m"] >= 3000 and brief.get("prior_ams") is None:
        return {
            "slot": "prior_ams",
            "text": "隊伍裡有沒有人過去在高山出現過頭暈、頭痛或噁心？這會改變上升策略，我不會替你們假設沒有。",
            "options": [
                {"id": "no", "label": "沒有"},
                {"id": "yes", "label": "有"},
            ],
        }
    return None
