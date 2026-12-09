"""生成之後才稽核。沒有 evidence_id 的數字不留下。"""

from app.evidence.ledger import Ledger


def audit(claims: list[dict], ledger: Ledger) -> dict:
    kept = []
    dropped = []
    for claim in claims:
        ids = [item for item in claim.get("evidence_ids", []) if item]
        if not ids or any(not ledger.exists(item) for item in ids):
            dropped.append({**claim, "reason": "沒有有效來源"})
            continue
        kept.append(claim)
    total = len(kept) + len(dropped)
    egr = 1.0 if total == 0 else len(kept) / total
    return {
        "claims": len(kept),
        "dropped": dropped,
        "egr": round(egr, 3),
        "items": kept,
    }
