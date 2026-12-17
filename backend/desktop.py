"""Sonora como app de escritorio.

Al abrirla: arranca el motor (FastAPI + yt-dlp) en un puerto local aleatorio y
muestra la interfaz en una ventana nativa (WebView2). Al cerrar la ventana se
apaga todo: no queda nada corriendo en segundo plano.
"""
from __future__ import annotations

import ctypes
import os
import socket
import sys
import threading
import time
from pathlib import Path

APP_NAME = "Sonora"
FROZEN = getattr(sys, "frozen", False)  # True dentro del .exe de PyInstaller
LOCAL_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home()) / APP_NAME


# ---- Windows: instancia Ãºnica y prioridad baja -----------------------------
# Declaramos los tipos: sin esto ctypes recorta los HANDLE de 64 bits a 32
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
HANDLE = ctypes.c_void_p
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
kernel32.CreateMutexW.restype = HANDLE
kernel32.GetCurrentProcess.restype = HANDLE
kernel32.SetPriorityClass.argtypes = [HANDLE, ctypes.c_uint32]
kernel32.SetPriorityClass.restype = ctypes.c_bool
user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
user32.FindWindowW.restype = HANDLE
user32.ShowWindow.argtypes = [HANDLE, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [HANDLE]

_mutex = None


def already_running() -> bool:
    """Si Sonora ya estÃ¡ abierta, la trae al frente y devuelve True."""
    global _mutex
    # el mutex vive mientras este proceso viva
    _mutex = kernel32.CreateMutexW(None, False, "Local\\SonoraDesktopApp")
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    hwnd = user32.FindWindowW(None, APP_NAME)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    return True


def lower_priority() -> None:
    """Prioridad 'por debajo de lo normal': tu DAW siempre va primero.

    Windows hace que los procesos hijos (ffmpeg) hereden esta prioridad.
    """
    BELOW_NORMAL_PRIORITY_CLASS = 0x4000
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS)


# ---- PreparaciÃ³n del entorno antes de importar la app ---------------------
def prepare_environment() -> None:
    LOCAL_DIR.mkdir(parents=True, exist_ok=True)
    if FROZEN:
        # En el .exe no hay consola: los mensajes van a un archivo de log
        log = open(LOCAL_DIR / "sonora.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
        os.environ.setdefault("SONORA_FRONTEND_DIST", str(Path(sys._MEIPASS) / "frontend_dist"))
    os.environ["SONORA_DESKTOP"] = "1"
    os.environ.setdefault("SONORA_DOWNLOAD_DIR", str(LOCAL_DIR / "tmp"))
    os.environ.setdefault("SONORA_FILE_TTL_MINUTES", "10")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ---- Puente con la ventana (lo que la interfaz no puede hacer sola) -------
class Bridge:
    def __init__(self) -> None:
        self._window = None

    def choose_folder(self) -> str | None:
        import webview

        folder_dialog = getattr(getattr(webview, "FileDialog", None), "FOLDER", None)
        if folder_dialog is None:
            folder_dialog = webview.FOLDER_DIALOG  # pywebview < 5
        result = self._window.create_file_dialog(folder_dialog)
        return result[0] if result else None


def main() -> None:
    if already_running():
        return
    lower_priority()
    prepare_environment()

    import webview

    bridge = Bridge()
    # La ventana aparece enseguida con "Iniciandoâ€¦"; el motor carga detrÃ¡s
    window = webview.create_window(
        APP_NAME,
        html=SPLASH_HTML,
        js_api=bridge,
        width=860,
        height=780,
        min_size=(480, 560),
        background_color="#121014",
    )
    bridge._window = window
    state: dict = {}

    def start_engine() -> None:
        import uvicorn

        from app.main import app

        port = free_port()
        server = uvicorn.Server(
            uvicorn.Config(app, host="127.0.0.1", port=port, log_config=None, access_log=False)
        )
        state["server"] = server
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while not server.started:
            if not thread.is_alive():
                window.evaluate_js(
                    "document.body.innerHTML='<p>El motor de Sonora no pudo arrancar.</p>'"
                )
                return
            time.sleep(0.05)
        window.load_url(f"http://127.0.0.1:{port}")

    # start_engine corre en otro hilo una vez abierta la ventana
    webview.start(start_engine, private_mode=False, storage_path=str(LOCAL_DIR / "webview"))

    # La ventana se cerrÃ³: apagamos el motor y salimos del todo
    if server := state.get("server"):
        server.should_exit = True
        time.sleep(0.5)
    os._exit(0)  # corta tambiÃ©n conversiones a medias


SPLASH_HTML = """<!doctype html><html><body style="margin:0;height:100vh;display:grid;
place-items:center;background:#121014;color:#a39ba8;font-family:'Segoe UI',sans-serif">
<div style="text-align:center"><div style="width:64px;height:64px;margin:0 auto 16px;
border-radius:16px;background:#ff6b3d;color:#fff;font-size:34px;display:grid;
place-items:center">&#9834;</div>Iniciando Sonoraâ€¦</div></body></html>"""


if __name__ == "__main__":
    main()
