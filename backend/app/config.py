"""Configuración leída de variables de entorno."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Carpeta temporal donde se guardan los MP3 antes de que el usuario los baje
DOWNLOAD_DIR = Path(os.getenv("SONORA_DOWNLOAD_DIR", BASE_DIR / "downloads"))

# Cuántas conversiones a la vez
MAX_WORKERS = int(os.getenv("SONORA_MAX_WORKERS", "2"))

# Minutos que se conserva un MP3 en el servidor antes de borrarlo
FILE_TTL_MINUTES = int(os.getenv("SONORA_FILE_TTL_MINUTES", "30"))

# Duración máxima permitida del video (segundos) para evitar descargas enormes
MAX_DURATION = int(os.getenv("SONORA_MAX_DURATION", str(60 * 60)))

# Ruta a ffmpeg si no está en el PATH
FFMPEG_LOCATION = os.getenv("SONORA_FFMPEG_LOCATION") or None

# Runtimes JS que yt-dlp puede usar para resolver YouTube (deno, node, bun)
JS_RUNTIMES = [r.strip() for r in os.getenv("SONORA_JS_RUNTIMES", "deno,node").split(",") if r.strip()]

# Archivo de cookies opcional (formato Netscape) por si YouTube pide verificación
COOKIES_FILE = os.getenv("SONORA_COOKIES_FILE") or None

# Orígenes permitidos para CORS (en desarrollo, el servidor de Vite)
CORS_ORIGINS = [o.strip() for o in os.getenv("SONORA_CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Carpeta con el build de React; si existe, el backend la sirve
FRONTEND_DIST = Path(os.getenv("SONORA_FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))

ALLOWED_BITRATES = {128, 192, 256, 320}

# Modo escritorio: los MP3 se guardan directo en la carpeta elegida por el usuario
DESKTOP_MODE = os.getenv("SONORA_DESKTOP") == "1"

# Clave para usar la app. Si está vacía, cualquiera con el link puede usarla.
# En la nube conviene ponerla para que extraños no gasten tu servidor.
ACCESS_KEY = os.getenv("SONORA_ACCESS_KEY") or None
