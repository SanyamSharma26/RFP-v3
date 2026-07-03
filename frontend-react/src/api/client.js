// In dev: BASE='' so requests go to localhost:5173 and Vite proxies them to :8000 (no CORS).
// In production: use VITE_API_URL or fall back to the backend URL.
const BASE = import.meta.env.DEV ? '' : (import.meta.env.VITE_API_URL || 'http://localhost:8000')

async function req(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, opts)
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try { const j = await res.json(); msg = j.detail || msg } catch {}
    throw new Error(msg)
  }
  return res
}

export async function uploadFile(file) {
  const fd = new FormData()
  fd.append('file', file)
  const res = await req('/rfp/upload', { method: 'POST', body: fd })
  return res.json()
}

export async function getResult(jobId) {
  const res = await req(`/rfp/${jobId}/result`)
  return res.json()
}

export function subscribeEvents(jobId, { onStep, onStatus, onDone, onError }) {
  const es = new EventSource(`${BASE}/rfp/${jobId}/events`)
  es.addEventListener('step',   e => onStep  && onStep(JSON.parse(e.data)))
  es.addEventListener('status', e => onStatus && onStatus(JSON.parse(e.data)))
  es.addEventListener('done',   e => { onDone && onDone(JSON.parse(e.data)); es.close() })
  es.addEventListener('error',  e => { onError && onError(e); es.close() })
  return () => es.close()
}

export async function downloadPdf(jobId, type = '') {
  // type: '' | '/ba' | '/architect' | '/pm'
  const res = await req(`/rfp/${jobId}/download${type}`)
  return res.blob()
}

export function triggerDownload(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename
  document.body.appendChild(a); a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}
