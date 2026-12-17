# Sonora 🎵

Convertidor de YouTube a MP3 con interfaz web. Pegas un enlace, eliges la calidad y bajas la canción con portada y metadatos.

## Stack

| Parte | Tecnología |
|---|---|
| Backend | Python + FastAPI + [yt-dlp](https://github.com/yt-dlp/yt-dlp) + ffmpeg |
| Frontend | React + TypeScript + Vite |
| Despliegue | Una sola imagen Docker (FastAPI sirve también la interfaz) |

```
sonora/
├── backend/
│   ├── app/
│   │   ├── main.py         # API (endpoints /api/...)
│   │   ├── downloader.py   # yt-dlp, conversión y cola de trabajos
│   │   └── config.py       # variables de entorno
│   └── requirements.txt
├── frontend/               # React (Vite)
│   └── src/App.tsx, api.ts, index.css
├── Dockerfile
└── dev.ps1                 # arranca todo en desarrollo
```

## Cómo funciona

1. `POST /api/info` → título, artista, duración y miniatura del video.
2. `POST /api/jobs` → crea un trabajo de conversión (en segundo plano).
3. `GET /api/jobs/{id}` → la interfaz consulta el progreso cada segundo.
4. `GET /api/jobs/{id}/file` → descarga el MP3. Los archivos se borran solos a los 30 min.

## Desarrollo local

Requisitos: Python 3.11+, Node 20+, ffmpeg en el PATH.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd ..\frontend
npm install
cd ..
.\dev.ps1
```

Abre http://localhost:5173.

### Uso diario sin modo desarrollo

```powershell
cd frontend; npm run build; cd ..\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Abre http://localhost:8000 (o la IP de tu PC desde el celular en la misma red).

## App de escritorio (recomendado para uso personal)

`Sonora.exe` abre una ventana propia, arranca el motor al abrirla y apaga todo al cerrarla.
Guarda los MP3 directo en la carpeta que elijas (por defecto `Música\Sonora`) y convierte
con prioridad baja para no interferir con tu DAW.

```powershell
.\build.ps1                                   # genera dist\Sonora\Sonora.exe (y actualiza yt-dlp)
.\desktop\install-shortcuts.ps1               # accesos directos en Escritorio y menú Inicio
```

Requiere `ffmpeg` y `node` en el PATH. Cuando las descargas empiecen a fallar porque
YouTube cambió algo, vuelve a ejecutar `.\build.ps1`.

Para probarla sin empaquetar: `backend\.venv\Scripts\python.exe backend\desktop.py`.

## Despliegue con Docker

```bash
docker build -t sonora .
docker run -d -p 8000:8000 --name sonora sonora
```

Sirve en cualquier VPS o servicio que acepte Docker (Render, Railway, Fly.io…).

> ⚠️ YouTube suele bloquear IPs de centros de datos ("Sign in to confirm you're not a bot").
> Funciona mejor en tu PC o en un servidor casero. Si despliegas en la nube y aparece ese
> error, exporta las cookies de tu navegador a `cookies.txt` y monta el archivo:
> `docker run -v ./cookies.txt:/cookies.txt -e SONORA_COOKIES_FILE=/cookies.txt ...`

## Variables de entorno

| Variable | Por defecto | Uso |
|---|---|---|
| `SONORA_MAX_WORKERS` | `2` | Conversiones simultáneas |
| `SONORA_FILE_TTL_MINUTES` | `30` | Minutos antes de borrar un MP3 |
| `SONORA_MAX_DURATION` | `3600` | Duración máxima del video (s) |
| `SONORA_COOKIES_FILE` | — | Cookies de YouTube (formato Netscape) |
| `SONORA_JS_RUNTIMES` | `deno,node` | Runtime JS para yt-dlp |
| `SONORA_FFMPEG_LOCATION` | — | Ruta a ffmpeg si no está en el PATH |

## Mantenimiento

YouTube cambia a menudo; si las descargas fallan, actualiza yt-dlp:

```powershell
backend\.venv\Scripts\python.exe -m pip install -U "yt-dlp[default]"
```

Úsalo solo con contenido que tengas derecho a descargar.
