"""關鍵字混合檢索的原型：先看路線與時效，再依詞重疊排序。"""

import re

from app.data_store import knowledge_doc

_TOKEN = re.compile(r"[A-Za-z0-9]+|[\u4e00-\u9fff]{2,}")


def _tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(text or ""))


def search(query: str, route_id: str | None = None, limit: int = 4) -> list[dict]:
    cards = knowledge_doc()["cards"]
    wanted = _tokens(query)
    ranked = []
    for card in cards:
        if route_id and card["routes"] and route_id not in card["routes"]:
            # 通用卡片 routes 為空，仍可命中；專屬卡片只在該路線出現。
            continue
        hay = _tokens(card["title"] + card["text"] + " ".join(card["keywords"]))
        overlap = len(wanted & hay) if wanted else 0
        keyword_bonus = sum(1 for word in card["keywords"] if word and word in query)
        route_bonus = 0.4 if route_id and route_id in card["routes"] else 0
        score = overlap + keyword_bonus + route_bonus
        if score <= 0 and wanted:
            continue
        ranked.append((score, card))
    if not ranked:
        ranked = [(0.1, card) for card in cards if not card["routes"]][:limit]
    ranked.sort(key=lambda item: item[0], reverse=True)
    hits = []
    for score, card in ranked[:limit]:
        hits.append(
            {
                "id": card["id"],
                "title": card["title"],
                "text": card["text"],
                "tier": card["tier"],
                "source": card["source"],
                "url": card["url"],
                "observed_at": card["observed_at"],
                "score": round(score, 2),
            }
        )
    return hits
