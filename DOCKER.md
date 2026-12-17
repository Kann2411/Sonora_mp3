# Aprendiendo Docker con Sonora 🐳

## 1. ¿Qué es Docker, en una frase?

Docker empaqueta una aplicación **con todo lo que necesita** (Python, ffmpeg, librerías…) en una
"caja" que corre igual en tu PC, en la de un amigo o en un servidor en la nube.

Sin Docker, para usar Sonora necesitas instalar Python, Node, ffmpeg, crear el `.venv`, etc.
Con Docker, solo necesitas Docker.

## 2. Los 4 conceptos que importan

| Concepto | Analogía musical | En Sonora |
|---|---|---|
| **Dockerfile** | La partitura: instrucciones paso a paso | [`Dockerfile`](Dockerfile) |
| **Imagen** | La grabación final (master), inmutable | `sonora:latest` |
| **Contenedor** | Una reproducción de ese master, en marcha | el proceso que sirve http://localhost:8000 |
| **Compose** | La sesión del DAW: guarda la configuración para no repetirla | [`docker-compose.yml`](docker-compose.yml) |

Flujo: `Dockerfile` → (**build**) → `imagen` → (**run**) → `contenedor`.

### Cómo lee Docker nuestro Dockerfile

```dockerfile
FROM node:24-alpine AS frontend   # etapa 1: parte de una imagen que ya trae Node
RUN npm ci && npm run build       #   compila React → carpeta dist/

FROM python:3.13-slim             # etapa 2: parte de una imagen con Python
RUN apt-get install ffmpeg ...    #   instala ffmpeg y deno
RUN pip install -r requirements.txt
COPY --from=frontend ... dist     #   copia SOLO el resultado de la etapa 1
CMD uvicorn app.main:app ...      #   lo que se ejecuta al arrancar el contenedor
```

Esto se llama **multi-stage build**: Node solo se usa para compilar y no queda en la imagen final,
así pesa menos.

Cada línea es una **capa** que Docker guarda en caché. Si solo cambias `App.tsx`, no reinstala
ffmpeg: reutiliza las capas que no cambiaron. Por eso copiamos `requirements.txt` antes que el
código.

## 3. Instalar Docker en Windows (una sola vez)

1. Abre PowerShell **como administrador** e instala WSL 2 (Docker lo usa por debajo):
   ```powershell
   wsl --install
   ```
   Reinicia la PC cuando te lo pida.
2. Descarga e instala **Docker Desktop** desde https://www.docker.com/products/docker-desktop/
   o con winget:
   ```powershell
   winget install -e --id Docker.DockerDesktop
   ```
3. Abre Docker Desktop y espera a que diga *Engine running*.
4. Comprueba en una terminal nueva:
   ```powershell
   docker --version
   docker run --rm hello-world
   ```
   Si ves "Hello from Docker!", ya está.

> 💡 En **Settings → General** desmarca *Start Docker Desktop when you sign in* para que no
> consuma memoria mientras produces música. Ábrelo solo cuando vayas a descargar.

## 4. Usar Sonora con Docker (lo del día a día)

Desde la carpeta del proyecto (`sonora`):

```powershell
docker compose up -d
```
La primera vez tarda unos minutos (construye la imagen). Después arranca en segundos.
Abre **http://localhost:8000**, pega el link y descarga.

Cuando termines:
```powershell
docker compose down
```

Eso es todo: **abrir Docker Desktop → `up -d` → descargar → `down`**.

## 5. Comandos para entender qué pasa

| Comando | Qué hace |
|---|---|
| `docker compose ps` | ¿Está corriendo? |
| `docker compose logs -f` | Ver los mensajes del servidor en vivo (Ctrl+C para salir) |
| `docker compose up -d --build` | Reconstruir tras cambiar código |
| `docker compose restart` | Reiniciar |
| `docker images` | Imágenes guardadas en tu PC |
| `docker ps -a` | Todos los contenedores (también los detenidos) |
| `docker exec -it sonora sh` | Entrar "dentro" del contenedor (escribe `exit` para salir) |
| `docker system df` | Cuánto disco usa Docker |
| `docker system prune` | Borrar lo que ya no se usa (pide confirmación) |

### Lo mismo sin Compose (para entender qué hace Compose por ti)

```powershell
docker build -t sonora .                              # Dockerfile → imagen
docker run -d -p 8000:8000 --name sonora sonora       # imagen → contenedor
docker stop sonora                                    # detener
docker rm sonora                                      # borrar el contenedor
```

`-d` = en segundo plano · `-p 8000:8000` = puerto de tu PC : puerto del contenedor ·
`--name` = nombre para referirte a él.

## 6. Ejercicios para practicar

1. **Cambia el puerto**: en `docker-compose.yml` pon `"9000:8000"`, haz `docker compose up -d`
   y entra a http://localhost:9000. Entiendes así el mapeo de puertos.
2. **Mira dentro**: `docker exec -it sonora sh`, luego `ls /tmp/sonora` mientras conviertes una
   canción. Verás el MP3 creándose dentro del contenedor, no en tu disco.
3. **Variables de entorno**: cambia `SONORA_FILE_TTL_MINUTES` a `"5"`, `up -d` otra vez, y
   comprueba con `docker compose logs` que el contenedor se recreó.
4. **Actualiza yt-dlp** (cuando YouTube cambie algo): `docker compose build --no-cache` y
   `docker compose up -d`. Reconstruye la imagen con la versión más nueva.

## 7. Problemas comunes

| Síntoma | Solución |
|---|---|
| `docker: command not found` / no se reconoce | Docker Desktop no está abierto o falta reiniciar la terminal |
| `port is already allocated` | Algo usa el 8000 (¿el uvicorn local?). Ciérralo o usa otro puerto |
| La descarga dice "Sign in to confirm you're not a bot" | Necesitas cookies (ver README) |
| Docker ocupa mucho disco | `docker system prune` |
