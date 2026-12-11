"""模型只把已經算完的結果說清楚。沒有金鑰就不呼叫，也不改判定。"""

import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.tools.cwa import load_local_env

ROOT = Path(__file__).resolve().parents[1]
PROMPT = (ROOT / "app" / "prompts" / "system.md").read_text(encoding="utf-8")


def _settings() -> tuple[str, str, str] | None:
    load_local_env()
    key = os.environ.get("LLM_API_KEY", "").strip()
    if not key:
        return None
    base = os.environ.get("LLM_BASE_URL", "").strip().rstrip("/")
    model = os.environ.get("LLM_MODEL", "").strip()
    if not base:
        if key.startswith("gsk_"):
            base = "https://api.groq.com/openai/v1"
            model = model or "llama-3.3-70b-versatile"
        elif key.startswith("AIza") or key.startswith("AQ."):
            base = "https://generativelanguage.googleapis.com/v1beta/openai"
            model = model or "gemini-3.5-flash-lite"
        else:
            base = "https://api.openai.com/v1"
            model = model or "gpt-4o-mini"
    return key, base, model or "gpt-4o-mini"


def complete(user: str) -> str | None:
    settings = _settings()
    if settings is None:
        return None
    key, base, model = settings
    payload = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": user},
            ],
        }
    ).encode("utf-8")
    request = Request(
        f"{base}/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "TrailGuardTW",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=25) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError):
        return None
    content = data.get("choices", [{}])[0].get("message", {}).get("content")
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    text = _readable(str(content or ""))
    return text or None


def _readable(text: str) -> str:
    cleaned = re.sub(r"\s*\[[^\]]*ev_[^\]]*\]", "", text)
    cleaned = re.sub(r"\s*\[ev_[^\]]+\]", "", cleaned)
    cleaned = re.sub(r"\bev_[A-Za-z0-9_]+\b", "", cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def explain_decision(packet: dict) -> str | None:
    return complete(
        "下面這包 JSON 是已經算完的結論。用平常的語氣寫三到五句，像在跟隊友講，不要像報告。"
        "只能講這包裡的判定、理由和不能進山的情況，不可以新增數字、時間、藥量或保證安全。"
        "不要寫編號、方括號或「協調者」。若狀態是 NO_GO 或 HOLD，第一句就講為什麼不能出發。\n"
        + json.dumps(packet, ensure_ascii=False)
    )


def answer_knowledge(question: str, hits: list[dict]) -> str | None:
    cards = [{"title": hit["title"], "text": hit["text"], "source": hit["source"]} for hit in hits]
    return complete(
        "用平常的語氣回答這個行前問題，像在跟隊友講。只能根據下面的資料，不要補資料裡沒有的數字或電話。"
        "資料不夠就直接說目前答不了。\n"
        f"問題：{question}\n"
        + json.dumps(cards, ensure_ascii=False)
    )
