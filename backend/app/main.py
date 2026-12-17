"""API de Sonora: YouTube -> MP3."""
from __future__ import annotations

import asyncio
import os
import secrets
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, settings
from .downloader import InvalidUrl, JobManager, get_info

jobs = JobManager()


async def _cleanup_loop() -> None:
    while True:
        await asyncio.sleep(60)
        await run_in_threadpool(jobs.cleanup)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_cleanup_loop())
    yield
    task.cancel()


app = FastAPI(title="Sonora", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UrlIn(BaseModel):
    url: str


class JobIn(BaseModel):
    url: str
    bitrate: int = 192


def require_key(x_access_key: str | None = Header(default=None)) -> None:
    """Exige la clave en las rutas que gastan recursos del servidor.

    Las rutas de estado/descarga de un trabajo no la piden: el id del trabajo
    es un UUID aleatorio imposible de adivinar, y así el enlace <a> funciona.
    """
    if config.ACCESS_KEY and not secrets.compare_digest(
        (x_access_key or "").encode(), config.ACCESS_KEY.encode()
    ):
        raise HTTPException(401, "Clave de acceso incorrecta.")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def public_config():
    data = {"key_required": bool(config.ACCESS_KEY), "desktop": config.DESKTOP_MODE}
    if config.DESKTOP_MODE:
        data |= settings.load()
    return data


# ---- Solo modo escritorio (la app corre en la PC del usuario) -----------
def require_desktop() -> None:
    if not config.DESKTOP_MODE:
        raise HTTPException(403, "Solo disponible en la app de escritorio.")


class SettingsIn(BaseModel):
    output_dir: str | None = None
    bitrate: int | None = None


@app.post("/api/settings", dependencies=[Depends(require_desktop)])
def update_settings(body: SettingsIn):
    changes = body.model_dump(exclude_none=True)
    if "output_dir" in changes:
        path = Path(changes["output_dir"]).expanduser()
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise HTTPException(400, f"No se pudo usar esa carpeta: {exc}") from exc
        changes["output_dir"] = str(path)
    if changes.get("bitrate") not in (None, *config.ALLOWED_BITRATES):
        raise HTTPException(400, "Calidad no válida.")
    return settings.save(**changes)


@app.post("/api/open-folder", dependencies=[Depends(require_desktop)])
def open_folder():
    os.startfile(settings.output_dir())  # type: ignore[attr-defined]  # solo Windows
    return {"ok": True}


@app.post("/api/jobs/{job_id}/reveal", dependencies=[Depends(require_desktop)])
def reveal(job_id: str):
    job = jobs.get(job_id)
    path = jobs.file_path(job) if job else None
    if not path:
        raise HTTPException(404, "El archivo ya no está.")
    subprocess.Popen(["explorer", "/select,", str(path)])
    return {"ok": True}


@app.get("/api/auth", dependencies=[Depends(require_key)])
def check_auth():
    return {"ok": True}


@app.post("/api/info", dependencies=[Depends(require_key)])
async def info(body: UrlIn):
    try:
        return await run_in_threadpool(get_info, body.url)
    except InvalidUrl as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"No se pudo leer el video: {exc}") from exc


@app.post("/api/jobs", status_code=201, dependencies=[Depends(require_key)])
def create_job(body: JobIn):
    if body.bitrate not in config.ALLOWED_BITRATES:
        raise HTTPException(400, f"Calidad no válida. Usa {sorted(config.ALLOWED_BITRATES)}")
    try:
        return jobs.create(body.url, body.bitrate).public()
    except InvalidUrl as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Trabajo no encontrado o expirado.")
    return job.public()


@app.get("/api/jobs/{job_id}/file")
def job_file(job_id: str):
    job = jobs.get(job_id)
    path = jobs.file_path(job) if job else None
    if not path:
        raise HTTPException(404, "El archivo no está listo o ya expiró.")
    return FileResponse(path, media_type="audio/mpeg", filename=path.name)


# En producción, el mismo servidor sirve la interfaz de React
if config.FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="frontend")
