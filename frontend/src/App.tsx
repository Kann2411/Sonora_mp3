import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type AppConfig, type Job, type VideoInfo } from './api'

const BITRATES = [128, 192, 256, 320]

const STATUS_LABEL: Record<Job['status'], string> = {
  queued: 'En cola…',
  downloading: 'Descargando audio…',
  converting: 'Convirtiendo a MP3…',
  done: 'Listo',
  error: 'Error',
}

type Entry = { job: Job; info: VideoInfo }

function formatDuration(seconds: number | null) {
  if (!seconds) return ''
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = String(Math.floor(seconds % 60)).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}

function looksLikeYoutube(text: string) {
  return /^(https?:\/\/)?([\w-]+\.)?(youtube\.com|youtu\.be)\//i.test(text.trim())
}

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(null)
  const [url, setUrl] = useState('')
  const [bitrate, setBitrate] = useState(192)
  const [info, setInfo] = useState<VideoInfo | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [entries, setEntries] = useState<Entry[]>([])
  const desktop = config?.desktop ?? false

  useEffect(() => {
    api
      .config()
      .then((c) => {
        setConfig(c)
        if (c.bitrate) setBitrate(c.bitrate)
      })
      .catch(() => setConfig({ key_required: false, desktop: false }))
  }, [])

  async function lookup(link: string) {
    if (!link.trim()) return
    setLoading(true)
    setError(null)
    setInfo(null)
    try {
      setInfo(await api.info(link))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  function onPaste(e: React.ClipboardEvent<HTMLInputElement>) {
    const text = e.clipboardData.getData('text')
    if (looksLikeYoutube(text)) {
      e.preventDefault()
      setUrl(text.trim())
      lookup(text.trim()) // pegar = buscar, sin pulsar nada más
    }
  }

  async function convert() {
    if (!info) return
    setError(null)
    try {
      const job = await api.createJob(info.url, bitrate)
      setEntries((prev) => [{ job, info }, ...prev])
      setInfo(null)
      setUrl('')
    } catch (err) {
      setError((err as Error).message)
    }
  }

  function changeBitrate(value: number) {
    setBitrate(value)
    if (desktop) api.saveSettings({ bitrate: value }).catch(() => {})
  }

  async function changeFolder() {
    const folder = await window.pywebview?.api.choose_folder()
    if (!folder) return
    try {
      setConfig(await api.saveSettings({ output_dir: folder }))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const updateJob = useCallback((job: Job) => {
    setEntries((prev) => prev.map((e) => (e.job.id === job.id ? { ...e, job } : e)))
  }, [])

  return (
    <main className="shell">
      <header className="brand">
        <span className="logo" aria-hidden>♪</span>
        <div>
          <h1>Sonora</h1>
          <p>Pega un enlace de YouTube y llévate la canción en MP3.</p>
        </div>
      </header>

      {desktop && config?.output_dir && (
        <div className="destination">
          <span className="label">Guardando en</span>
          <span className="path" title={config.output_dir}>
            {config.output_dir}
          </span>
          <button className="ghost" onClick={changeFolder}>
            Cambiar
          </button>
          <button className="ghost" onClick={() => api.openFolder()}>
            Abrir
          </button>
        </div>
      )}

      <form
        className="search"
        onSubmit={(e) => {
          e.preventDefault()
          lookup(url)
        }}
      >
        <input
          type="url"
          placeholder="Pega aquí el enlace de YouTube"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          onPaste={onPaste}
          aria-label="Enlace de YouTube"
          autoFocus
        />
        <button type="submit" disabled={loading || !url.trim()}>
          {loading ? 'Buscando…' : 'Buscar'}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {info && (
        <section className="card preview">
          {info.thumbnail && <img src={info.thumbnail} alt="" />}
          <div className="meta">
            <h2>{info.title}</h2>
            <p>
              {info.artist}
              {info.duration ? ` · ${formatDuration(info.duration)}` : ''}
            </p>
            <div className="actions">
              <label>
                Calidad
                <select value={bitrate} onChange={(e) => changeBitrate(Number(e.target.value))}>
                  {BITRATES.map((b) => (
                    <option key={b} value={b}>
                      {b} kbps
                    </option>
                  ))}
                </select>
              </label>
              <button onClick={convert}>Convertir a MP3</button>
            </div>
          </div>
        </section>
      )}

      {entries.length > 0 && (
        <section className="list">
          <h3>Tus descargas</h3>
          {entries.map((e) => (
            <JobRow key={e.job.id} entry={e} desktop={desktop} onUpdate={updateJob} />
          ))}
        </section>
      )}

      <footer>Úsalo solo con contenido que tengas derecho a descargar.</footer>
    </main>
  )
}

function JobRow({
  entry,
  desktop,
  onUpdate,
}: {
  entry: Entry
  desktop: boolean
  onUpdate: (j: Job) => void
}) {
  const { job, info } = entry
  const finished = job.status === 'done' || job.status === 'error'
  const autoDownloaded = useRef(false)

  // Consulta el estado cada segundo hasta que termine
  useEffect(() => {
    if (finished) return
    const t = setInterval(async () => {
      try {
        onUpdate(await api.job(job.id))
      } catch {
        /* reintenta en el siguiente tick */
      }
    }, 1000)
    return () => clearInterval(t)
  }, [job.id, finished, onUpdate])

  // En la web, al terminar dispara la descarga del navegador una vez.
  // En escritorio no hace falta: el MP3 ya está en la carpeta elegida.
  useEffect(() => {
    if (!desktop && job.status === 'done' && !autoDownloaded.current) {
      autoDownloaded.current = true
      const a = document.createElement('a')
      a.href = api.fileUrl(job.id)
      a.click()
    }
  }, [desktop, job.status, job.id])

  const doneLabel = desktop ? `Guardado · ${job.filename}` : STATUS_LABEL.done

  return (
    <div className={`card row ${job.status}`}>
      {info.thumbnail && <img src={info.thumbnail} alt="" />}
      <div className="meta">
        <strong>{info.title}</strong>
        <span className="status">
          {job.status === 'error'
            ? job.error
            : job.status === 'done'
              ? doneLabel
              : STATUS_LABEL[job.status]}{' '}
          · {job.bitrate} kbps
        </span>
        {!finished && (
          <div className="bar">
            <div style={{ width: `${Math.max(job.progress, 4)}%` }} />
          </div>
        )}
      </div>
      {job.status === 'done' &&
        (desktop ? (
          <button className="download" onClick={() => api.reveal(job.id)}>
            Mostrar
          </button>
        ) : (
          <a className="download" href={api.fileUrl(job.id)}>
            Descargar
          </a>
        ))}
    </div>
  )
}
