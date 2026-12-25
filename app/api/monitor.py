"""Bounded single-worker monitor. Cron and the local timer share the same due-time check."""
import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
import hashlib
import logging
import os
import secrets
import time
from typing import Literal

import httpx
from fastapi import APIRouter, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, StrictInt

from app.api.routes import PlanBody
from app.data_store import route_by_id
from app.iot.monitoring import SCENES, observation, record, simulation
from app.iot.store import MonitorStore
from app.orchestrator.planner import plan
from app.schemas import PlanRequest
from app.tools.cwa import observation_for

router = APIRouter()
log = logging.getLogger(__name__)
DAY = 86400
LIVE_LIMIT = 30 * DAY
DEMO_LIMIT = 1800


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Start(BaseModel):
    route_id: str
    scene: str = "live"
    speed: Literal[1, 5, 10, 30] = 1
    brief: PlanBody | None = None
    candidate: Literal["safe", "balanced", "bold"] | None = None
    end_at: StrictInt | None = None


class Schedule(BaseModel):
    end_at: StrictInt


def check_end(end_at, scene, created, now):
    if end_at <= now:
        raise HTTPException(422, "預計結束時間已過，請選擇未來的時間。")
    limit = LIVE_LIMIT if scene == "live" else DEMO_LIMIT
    if end_at > created + limit:
        span = "30 天" if scene == "live" else "30 分鐘"
        raise HTTPException(422, f"自啟動起最長監控 {span}，請調整結束時間或稍後再建立。")
    return end_at


def baseline(body):
    if not body.brief:
        return {}
    if body.brief.route_id != body.route_id:
        raise HTTPException(422, "監控路線和行程不符")
    result = plan(PlanRequest(**{**body.brief.model_dump(), "query": ""}), explain=False)
    if not result["candidates"]:
        raise HTTPException(422, "請先補齊行程或單獨監控路線。")
    chosen = next(c for c in result["candidates"] if c["id"] == (body.candidate or result["recommended_id"]))
    day = min(chosen["days"], key=lambda d: d["slack_min"])
    return {"status": result["status"] if chosen["feasible"] or result["status"] == "NO_GO" else "HOLD",
            "name": chosen["name"], "day": day["day"], "date": body.brief.start_date,
            "return_at": chosen["return_at"],
            "buffer": day["slack_min"], "scenario": body.brief.scenario,
            "minutes": sum(s["plan_min"] for s in day["segments"])}


class Monitor:
    def __init__(self):
        self.store = MonitorStore()
        self.sessions = {}
        self.lock = asyncio.Lock()
        self.queue = asyncio.Queue(maxsize=64)
        self.listeners = {}
        self.ticking = False

    def get(self, key):
        item = self.sessions.get(key)
        if not item or item["expiry"] <= time.time():
            raise HTTPException(404, "監控已停止或逾期，請重新建立。")
        return item

    async def commit(self, key, item):
        if item is None:
            if self.sessions[key]["scene"] == "live":
                await asyncio.to_thread(self.store.remove, key)
            del self.sessions[key]
        else:
            if item["scene"] == "live":
                await asyncio.to_thread(self.store.save, key, item)
            self.sessions[key] = item
        for event in self.listeners.get(key, set()):
            event.set()

    async def start(self, body, base):
        async with self.lock:
            if len(self.sessions) >= 48:
                raise HTTPException(429, "監控任務已滿，請稍後再試。")
            token = secrets.token_urlsafe(32)
            now = int(time.time())
            live = body.scene == "live"
            end_at = body.end_at
            if end_at is None:
                end_at = base.get("return_at", now + DAY) if live else now + DEMO_LIMIT
            item = {"route_id": body.route_id, "scene": body.scene, "speed": 1 if live else body.speed,
                    "base": base, "state": "running", "created": now,
                    "expiry": check_end(end_at, body.scene, now, now),
                    "due": now, "elapsed": 0, "history": [], "events": [],
                    "topic": None if live else f"trailguard/device/{body.route_id}/telemetry",
                    "storage": ("PostgreSQL" if self.store.url else "SQLite") if live else "記憶體"}
            await self.commit(digest(token), item)
            return {"token": token, "session": item}

    async def schedule(self, key, end_at):
        async with self.lock:
            item = self.get(key)
            expiry = check_end(end_at, item["scene"], item["created"], int(time.time()))
            updated = {**item, "expiry": expiry}
            await self.commit(key, updated)
            return updated

    async def action(self, key, action):
        async with self.lock:
            item = deepcopy(self.get(key))
            if action == "stop":
                await self.commit(key, None)
                return {"state": "stopped"}
            if action == "ack":
                item["ack"] = int(time.time())
            else:
                item["state"] = "paused" if action == "pause" else "running"
            await self.commit(key, item)
            return item

    async def publish(self, now):
        for key, session in list(self.sessions.items()):
            if session["expiry"] <= now:
                async with self.lock:
                    # A concurrent schedule edit may have extended the deadline.
                    if key in self.sessions and self.sessions[key]["expiry"] <= now:
                        await self.commit(key, None)
            elif session["scene"] != "live" and session["state"] == "running" and session["due"] <= now:
                packet = simulation(session["scene"], session["elapsed"], session["route_id"])
                await self.queue.put((session["topic"], key, packet, now))

    async def subscribe(self):
        while True:
            topic, key, packet, now = await self.queue.get()
            try:
                async with self.lock:
                    item = self.sessions.get(key)
                    if (item and item["topic"] == topic and item["state"] == "running"
                            and item["due"] <= now and item["expiry"] > time.time()):
                        session = deepcopy(item)
                        record(session, packet or {"missing": "模擬裝置失聯，請檢查連線。", "source": "模擬 TG001"}, now)
                        session.update(due=now + 5, elapsed=session["elapsed"] + 5 * session["speed"])
                        await self.commit(key, session)
            finally:
                self.queue.task_done()

    async def tick(self):
        if self.ticking:
            return 0
        self.ticking = True
        try:
            return await self._check_due(int(time.time()))
        finally:
            self.ticking = False

    async def _check_due(self, now):
        count = 0
        observations = {}
        for key, item in list(self.sessions.items()):
            if item["scene"] != "live" or item["state"] != "running" or item["due"] > now or item["expiry"] <= now:
                continue
            rid = item["route_id"]
            if rid not in observations:
                observations[rid] = await asyncio.to_thread(observation_for, rid)
            updated = int(time.time())
            reading = observation(observations[rid], updated)
            async with self.lock:
                current = self.sessions.get(key)
                if not current or current["state"] != "running" or current["due"] > now or current["expiry"] <= updated:
                    continue
                session = deepcopy(current)
                changed = record(session, reading, updated)
                session["due"] = updated + (600 if not reading.get("missing") else 300)
                await self.commit(key, session)
                count += 1
            if changed and session["analysis"]["level"] != "normal":
                await self.notify(key, session)
        return count

    async def notify(self, key, session):
        url = os.getenv("MONITOR_WEBHOOK_URL", "")
        if not url.startswith("https://"):
            return
        message = {"route": session["route_id"], "event": session["events"][-1]}
        status = "傳送失敗"
        async with httpx.AsyncClient(timeout=5) as client:
            for _ in range(2):
                try:
                    response = await client.post(url, json=message, headers={"Idempotency-Key": f"{key[:16]}-{message['event']['at']}"})
                    if response.is_success:
                        status = "接收端已回應"
                        break
                except httpx.HTTPError:
                    pass
        async with self.lock:
            if key in self.sessions:
                await self.commit(key, {**self.sessions[key], "notification": status})

    async def background(self, live=False):
        while True:
            try:
                if live:
                    await self.tick()
                else:
                    await self.publish(int(time.time()))
            except Exception as exc:
                log.error("Monitor cycle failed: %s", type(exc).__name__)
            await asyncio.sleep(5 if live else 1)


log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    monitor = app.state.monitor = Monitor()
    try:
        monitor.sessions = await asyncio.to_thread(monitor.store.restore, int(time.time()))
    except Exception as exc:  # 資料庫未設定或連線失敗時，降級為空會話，不阻止應用啟動
        log.error("Monitor store restore failed: %s", type(exc).__name__)
        monitor.sessions = {}
    tasks = [asyncio.create_task(monitor.background()), asyncio.create_task(monitor.subscribe()),
             asyncio.create_task(monitor.background(live=True))]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def bearer(header):
    if not header.startswith("Bearer ") or len(header) > 256:
        raise HTTPException(401, "需要監控憑證")
    return header[7:]


@router.post("/api/monitor/start")
async def start(body: Start, request: Request):
    if not route_by_id(body.route_id) or body.scene not in SCENES:
        raise HTTPException(422, "路線或情境無效")
    return await request.app.state.monitor.start(body, await asyncio.to_thread(baseline, body))


@router.get("/api/monitor/status")
async def status(request: Request, authorization: str = Header("")):
    return request.app.state.monitor.get(digest(bearer(authorization)))


@router.patch("/api/monitor/schedule")
async def schedule(body: Schedule, request: Request, authorization: str = Header("")):
    return await request.app.state.monitor.schedule(digest(bearer(authorization)), body.end_at)


@router.get("/api/monitor/{section}")
async def records(section: Literal["history", "alerts", "decisions"], request: Request,
                  authorization: str = Header("")):
    session = request.app.state.monitor.get(digest(bearer(authorization)))
    if section == "history":
        return session["history"]
    return [event for event in session["events"] if section == "decisions" or event["level"] != "normal"]


@router.post("/api/monitor/tick")
async def tick(request: Request, authorization: str = Header("")):
    secret = os.getenv("MONITOR_CRON_SECRET", "")
    if len(secret) < 32 or not secrets.compare_digest(bearer(authorization).encode(), secret.encode()):
        raise HTTPException(403, "外部排程未啟用或憑證錯誤")
    return {"checked": await request.app.state.monitor.tick()}


@router.post("/api/monitor/{action}")
async def control(action: Literal["pause", "resume", "ack", "stop"], request: Request,
                  authorization: str = Header("")):
    return await request.app.state.monitor.action(digest(bearer(authorization)), action)


@router.websocket("/ws/monitor")
async def stream(ws: WebSocket):
    await ws.accept()
    manager = ws.app.state.monitor
    event = asyncio.Event()
    key = None
    try:
        key = digest(await asyncio.wait_for(ws.receive_text(), timeout=8))
        manager.get(key)
        manager.listeners.setdefault(key, set()).add(event)
        while True:
            event.clear()
            await ws.send_json(manager.get(key))
            try:
                await asyncio.wait_for(event.wait(), timeout=25)
            except asyncio.TimeoutError:
                await ws.send_json({"heartbeat": True})
    except HTTPException:
        await ws.close(code=4404)
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        if key in manager.listeners:
            manager.listeners[key].discard(event)
            if not manager.listeners[key]:
                del manager.listeners[key]
