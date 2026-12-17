"""Lógica de descarga/conversión con yt-dlp + ffmpeg y gestión de trabajos."""
from __future__ import annotations

import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from . import config, settings

YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


class InvalidUrl(ValueError):
    pass


def validate_url(url: str) -> str:
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in YOUTUBE_HOSTS:
        raise InvalidUrl("Solo se aceptan enlaces de YouTube.")
    return url


def _base_opts() -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,  # si el link trae &list=..., solo baja ese video
        "js_runtimes": {name: {} for name in config.JS_RUNTIMES},
    }
    if config.FFMPEG_LOCATION:
        opts["ffmpeg_location"] = config.FFMPEG_LOCATION
    if config.COOKIES_FILE:
        opts["cookiefile"] = config.COOKIES_FILE
    return opts


def get_info(url: str) -> dict:
    url = validate_url(url)
    with yt_dlp.YoutubeDL(_base_opts()) as ydl:
        info = ydl.extract_info(url, download=False)
    return {
        "id": info.get("id"),
        "title": info.get("track") or info.get("title"),
        "artist": info.get("artist") or info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "url": info.get("webpage_url") or url,
    }


@dataclass
class Job:
    id: str
    url: str
    bitrate: int
    status: str = "queued"  # queued | downloading | converting | done | error
    progress: float = 0.0  # 0..100
    title: str | None = None
    filename: str | None = None
    error: str | None = None
    saved_path: str | None = None  # solo en modo escritorio
    created_at: float = field(default_factory=time.time)
    finished_at: float | None = None

    def public(self) -> dict:
        data = asdict(self)
        data.pop("url")
        return data


class JobManager:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=config.MAX_WORKERS)
        config.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # ---- API pública -------------------------------------------------
    def create(self, url: str, bitrate: int) -> Job:
        url = validate_url(url)
        job = Job(id=uuid.uuid4().hex, url=url, bitrate=bitrate)
        with self._lock:
            self._jobs[job.id] = job
        self._pool.submit(self._run, job)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def file_path(self, job: Job) -> Path | None:
        if job.status != "done" or not job.filename:
            return None
        path = Path(job.saved_path) if job.saved_path else self._job_dir(job.id) / job.filename
        return path if path.exists() else None

    def cleanup(self) -> None:
        """Borra trabajos y archivos más viejos que el TTL."""
        limit = time.time() - config.FILE_TTL_MINUTES * 60
        with self._lock:
            expired = [j for j in self._jobs.values() if (j.finished_at or j.created_at) < limit
                       and j.status in ("done", "error")]
            for j in expired:
                self._jobs.pop(j.id, None)
        for j in expired:
            shutil.rmtree(self._job_dir(j.id), ignore_errors=True)
        # carpetas huérfanas (p. ej. tras reiniciar el servidor)
        for d in config.DOWNLOAD_DIR.iterdir():
            if d.is_dir() and d.stat().st_mtime < limit and self.get(d.name) is None:
                shutil.rmtree(d, ignore_errors=True)

    # ---- internos ----------------------------------------------------
    def _job_dir(self, job_id: str) -> Path:
        return config.DOWNLOAD_DIR / job_id

    def _run(self, job: Job) -> None:
        out_dir = self._job_dir(job.id)
        out_dir.mkdir(parents=True, exist_ok=True)

        def on_progress(d: dict) -> None:
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                job.status = "downloading"
                if total:
                    # la descarga ocupa el 0-90 %; la conversión el resto
                    job.progress = round(min(done / total, 1) * 90, 1)
            elif d["status"] == "finished":
                job.status = "converting"
                job.progress = 90.0

        def on_postprocess(d: dict) -> None:
            if d["status"] == "started":
                job.status = "converting"

        opts = _base_opts() | {
            "format": "bestaudio/best",
            "outtmpl": str(out_dir / "%(title).150B.%(ext)s"),
            "windowsfilenames": True,
            "writethumbnail": True,
            "progress_hooks": [on_progress],
            "postprocessor_hooks": [on_postprocess],
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": str(job.bitrate),
                },
                {"key": "FFmpegMetadata", "add_metadata": True},
                {"key": "EmbedThumbnail"},  # portada dentro del MP3
            ],
        }

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(job.url, download=False)
                job.title = info.get("title")
                duration = info.get("duration") or 0
                if duration > config.MAX_DURATION:
                    raise RuntimeError(
                        f"El video dura más de {config.MAX_DURATION // 60} minutos (límite)."
                    )
                job.status = "downloading"
                ydl.process_ie_result(info, download=True)
            mp3s = list(out_dir.glob("*.mp3"))
            if not mp3s:
                raise RuntimeError("No se generó el MP3.")
            job.filename = mp3s[0].name
            if config.DESKTOP_MODE:
                # En escritorio el MP3 va directo a la carpeta del usuario
                dest = _unique_path(settings.output_dir() / mp3s[0].name)
                shutil.move(mp3s[0], dest)
                shutil.rmtree(out_dir, ignore_errors=True)
                job.filename = dest.name
                job.saved_path = str(dest)
            job.progress = 100.0
            job.status = "done"
        except Exception as exc:  # noqa: BLE001
            job.status = "error"
            job.error = _friendly_error(exc)
            shutil.rmtree(out_dir, ignore_errors=True)
        finally:
            job.finished_at = time.time()


def _unique_path(path: Path) -> Path:
    """Evita sobrescribir: 'Canción.mp3' -> 'Canción (2).mp3'."""
    n = 2
    candidate = path
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def _friendly_error(exc: Exception) -> str:
    msg = str(exc)
    if "Sign in to confirm" in msg:
        return "YouTube pidió verificación (bot). Configura un archivo de cookies."
    if "Video unavailable" in msg or "Private video" in msg:
        return "El video no está disponible o es privado."
    return msg.replace("ERROR: ", "")[:300]
