export type VideoInfo = {
  id: string
  title: string
  artist: string | null
  duration: number | null
  thumbnail: string | null
  url: string
}

export type JobStatus = 'queued' | 'downloading' | 'converting' | 'done' | 'error'

export type Job = {
  id: string
  bitrate: number
  status: JobStatus
  progress: number
  title: string | null
  filename: string | null
  error: string | null
  saved_path: string | null
}

export type AppConfig = {
  key_required: boolean
  desktop: boolean
  output_dir?: string
  bitrate?: number
}

// Puente que expone la app de escritorio (pywebview) dentro de la ventana
declare global {
  interface Window {
    pywebview?: { api: { choose_folder: () => Promise<string | null> } }
  }
}

const KEY_STORAGE = 'sonora-access-key'

export const accessKey = {
  get: () => localStorage.getItem(KEY_STORAGE) ?? '',
  set: (k: string) => localStorage.setItem(KEY_STORAGE, k),
  clear: () => localStorage.removeItem(KEY_STORAGE),
}

export class UnauthorizedError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      'X-Access-Key': accessKey.get(),
      ...init?.headers,
    },
  })
  const data = await res.json().catch(() => ({}))
  if (res.status === 401) throw new UnauthorizedError(data.detail ?? 'Clave incorrecta')
  if (!res.ok) throw new Error(data.detail ?? `Error ${res.status}`)
  return data as T
}

export const api = {
  config: () => request<AppConfig>('/api/config'),
  saveSettings: (changes: { output_dir?: string; bitrate?: number }) =>
    request<AppConfig>('/api/settings', { method: 'POST', body: JSON.stringify(changes) }),
  openFolder: () => request<{ ok: true }>('/api/open-folder', { method: 'POST' }),
  reveal: (id: string) => request<{ ok: true }>(`/api/jobs/${id}/reveal`, { method: 'POST' }),
  checkKey: (key: string) => request<{ ok: true }>('/api/auth', { headers: { 'X-Access-Key': key } }),
  info: (url: string) =>
    request<VideoInfo>('/api/info', { method: 'POST', body: JSON.stringify({ url }) }),
  createJob: (url: string, bitrate: number) =>
    request<Job>('/api/jobs', { method: 'POST', body: JSON.stringify({ url, bitrate }) }),
  job: (id: string) => request<Job>(`/api/jobs/${id}`),
  fileUrl: (id: string) => `/api/jobs/${id}/file`,
}
