"""行前對話理解與摘要。模型沒有決策或執行工具的權限。"""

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


def configured() -> bool:
    return _settings() is not None


def complete(user: str, *, system: str = PROMPT, timeout: int = 25) -> str | None:
    settings = _settings()
    if settings is None:
        return None
    key, base, model = settings
    payload = json.dumps(
        {
            "model": model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
    ).encode("utf-8")
    try:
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
        with urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, OSError, ValueError):
        return None
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None
    if isinstance(content, list):
        content = "".join(part["text"] for part in content
                          if isinstance(part, dict) and isinstance(part.get("text"), str))
    if not isinstance(content, str):
        return None
    text = _readable(content)
    return text or None


def _readable(text: str) -> str:
    cleaned = re.sub(r"\s*\[[^\]]*ev_[^\]]*\]", "", text)
    cleaned = re.sub(r"\s*\[ev_[^\]]+\]", "", cleaned)
    cleaned = re.sub(r"\bev_[A-Za-z0-9_]+\b", "", cleaned)
    return re.sub(r"[ \t]{2,}", " ", cleaned).strip()


def explain_decision(packet: dict) -> str | None:
    return complete(
        "以下 JSON 是已算完的行前評估結果。請用精簡、平實的繁體中文寫 2 到 4 句重點摘要，直接講結論、關鍵理由與注意事項。"
        "禁止開場寒暄、禁止「總的來說」或「祝平安」等罐頭收尾、禁止反問使用者，也不可新增 JSON 以外的數字、時間、藥量或安全保證。"
        "不要寫編號、方括號或「協調者」。若狀態是 NO_GO 或 HOLD，第一句直接說明不能出發的原因。\n"
        + json.dumps(packet, ensure_ascii=False)
    )


def answer_knowledge(question: str, hits: list[dict]) -> str | None:
    cards = [{"title": hit["title"], "text": hit["text"], "source": hit["source"]} for hit in hits]
    return complete(
        "請根據以下資料卡片，用平實直接的繁體中文回答這個問題。第一句直接切入答案，不要寒暄（如「大家注意一下」），"
        "也不要在結尾反問使用者或補充卡片以外的數字與電話；若資料不足就直說目前查無相關紀錄。\n"
        f"問題：{question}\n"
        + json.dumps(cards, ensure_ascii=False)
    )
