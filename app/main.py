"""TrailGuard TW 網站與 API。"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.api.monitor import lifespan, router as monitor_router
from app.tools.cwa import enable_live, load_local_env

load_local_env()
enable_live()

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
REVALIDATE = {"Cache-Control": "no-cache"}

app = FastAPI(title="TrailGuard TW", version="0.3.0", lifespan=lifespan)
app.include_router(router, prefix="/api")
app.include_router(monitor_router)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html", headers=REVALIDATE)


@app.get("/styles.css")
def styles() -> FileResponse:
    return FileResponse(WEB / "styles.css", headers=REVALIDATE)


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(WEB / "app.js", media_type="application/javascript", headers=REVALIDATE)


@app.get("/static/agents.js", include_in_schema=False)
def agents() -> FileResponse:
    return FileResponse(WEB / "agents.js", media_type="application/javascript", headers=REVALIDATE)


app.mount("/static", StaticFiles(directory=WEB), name="static")
