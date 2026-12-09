"""TrailGuard TW 網站與 API。"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.tools.cwa import enable_live, load_local_env

load_local_env()
enable_live()

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"

app = FastAPI(title="TrailGuard TW", version="0.2.0")
app.include_router(router, prefix="/api")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


@app.get("/styles.css")
def styles() -> FileResponse:
    return FileResponse(WEB / "styles.css")


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(WEB / "app.js", media_type="application/javascript")


app.mount("/static", StaticFiles(directory=WEB), name="static")
