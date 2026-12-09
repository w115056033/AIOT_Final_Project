"""每個數字一列。沒有來源的 claim 不得進生成結果。"""

import hashlib
import json
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def make_id(prefix: str, payload: str) -> str:
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:10]
    return f"ev_{prefix}_{digest}"


class Ledger:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self._ids: set[str] = set()

    def add(
        self,
        prefix: str,
        claim: str,
        value: str,
        source_name: str,
        source_url: str,
        tier: str,
        observed_at: str,
        confidence: float,
        valid_to: str | None = None,
        note: str = "",
    ) -> str:
        payload = json.dumps(
            {"claim": claim, "value": value, "source": source_name, "observed_at": observed_at},
            ensure_ascii=False,
            sort_keys=True,
        )
        evidence_id = make_id(prefix, payload)
        if evidence_id in self._ids:
            return evidence_id
        self._ids.add(evidence_id)
        self.rows.append(
            {
                "evidence_id": evidence_id,
                "claim": claim,
                "value": value,
                "source": {"name": source_name, "url": source_url, "tier": tier},
                "observed_at": observed_at,
                "retrieved_at": _now(),
                "valid_from": observed_at,
                "valid_to": valid_to,
                "superseded_by": None,
                "confidence": round(confidence, 2),
                "hash": "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest(),
                "note": note,
                "status": "ok",
            }
        )
        return evidence_id

    def exists(self, evidence_id: str) -> bool:
        return evidence_id in self._ids

    def to_list(self) -> list[dict]:
        return list(self.rows)
