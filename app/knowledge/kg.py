"""由路線快照組出時序圖譜。邊上記錄觀測時間，方便回答「這筆還有效嗎」。"""

from app.data_store import routes_doc


def build_graph(route: dict, scenario: str, retrieved_at: str) -> dict:
    nodes = []
    edges = []

    def node(node_id: str, kind: str, name: str, **extra: object) -> None:
        nodes.append({"id": node_id, "kind": kind, "name": name, **extra})

    def edge(src: str, rel: str, dst: str, **extra: object) -> None:
        edges.append(
            {
                "source": src,
                "relation": rel,
                "target": dst,
                "observed_at": retrieved_at,
                "retrieved_at": retrieved_at,
                "valid_from": retrieved_at,
                "valid_to": None,
                "superseded_by": None,
                **extra,
            }
        )

    rid = route["id"]
    node(rid, "Route", route["name"], park=route["park"])
    node(f"{rid}:trailhead", "Trailhead", route["trailhead"])
    edge(rid, "startsAt", f"{rid}:trailhead")
    if route.get("hut_name"):
        node(f"{rid}:hut", "Hut", route["hut_name"])
        edge(rid, "staysAt", f"{rid}:hut", note="床位需另以當日抽籤結果為準")
    for point in route.get("comms") or []:
        cid = f"{rid}:comms:{point}"
        node(cid, "CommsPoint", point)
        edge(rid, "commsAt", cid)
    conflict = route.get("water_conflict") or {}
    if conflict:
        node(f"{rid}:water", "WaterSource", "取水", official=conflict.get("official", ""))
        edge(
            rid,
            "waterAt",
            f"{rid}:water",
            observed_at=conflict.get("community_observed_at") or retrieved_at,
            note=conflict.get("community", ""),
        )
    reg = f"{rid}:reg"
    node(reg, "Regulation", f"{route['park']}入園與步道規範", url=route.get("official_url", ""))
    edge(rid, "governedBy", reg)
    ev = f"{rid}:evidence"
    node(ev, "Evidence", routes_doc()["source_name"])
    edge(rid, "supportedBy", ev)

    for seg in route["segments"]:
        sid = f"{rid}:{seg['id']}"
        node(
            sid,
            "Segment",
            seg["name"],
            distance_km=seg["distance_km"],
            ascent_m=seg["ascent_m"],
            exposure=seg["exposure"],
        )
        edge(rid, "hasSegment", sid, valid_from="2026-04-01", note=f"第 {seg['day']} 天")

    if scenario == "closure":
        hazard = f"{rid}:hazard"
        node(hazard, "HazardEvent", "步道封閉")
        edge(rid, "affectedBy", hazard, valid_to=None, note="還沒有解除公告")
    else:
        opened = f"{rid}:hazard-open"
        node(opened, "HazardEvent", "目前資料中無封閉公告")
        edge(rid, "affectedBy", opened, note="最新開放與管制狀態請以國家公園官網當日公告為準")

    return {
        "route_id": rid,
        "retrieved_at": retrieved_at,
        "nodes": nodes,
        "edges": edges,
    }


def query_facts(graph: dict) -> list[dict]:
    """給介面的短問答，對應設計文件裡的三個時間問題。"""
    facts = []
    for edge in graph["edges"]:
        if edge["relation"] == "staysAt":
            target = next(node for node in graph["nodes"] if node["id"] == edge["target"])
            facts.append(
                {
                    "question": f"{target['name']}現在還有床位嗎？",
                    "answer": "系統僅記錄山屋資訊，實際床位須以國家公園中籤結果為準。",
                }
            )
        if edge["relation"] == "affectedBy":
            target = next(node for node in graph["nodes"] if node["id"] == edge["target"])
            facts.append(
                {
                    "question": "這條路封閉解除了嗎？",
                    "answer": target["name"] + "。最新開放與管制狀態請以國家公園官網當日公告為準。",
                }
            )
        if edge["relation"] == "waterAt":
            facts.append(
                {
                    "question": "這個水源可靠嗎？",
                    "answer": "以下並列官方資訊與近期山友回報：" + (edge.get("note") or "目前無更新紀錄。"),
                }
            )
    return facts
