import { useState, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { uploadFile } from '../api/client'

export default function UploadPage() {
  const navigate = useNavigate()
  const inputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [drag, setDrag] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')

  const accept = useCallback((f) => {
    if (!f) return
    const ext = f.name.split('.').pop().toLowerCase()
    if (!['pdf', 'docx'].includes(ext)) {
      setError('Only PDF and DOCX files are supported.')
      return
    }
    setError('')
    setFile(f)
  }, [])

  const onDrop = useCallback((e) => {
    e.preventDefault(); setDrag(false)
    accept(e.dataTransfer.files[0])
  }, [accept])

  const onDragOver = (e) => { e.preventDefault(); setDrag(true) }
  const onDragLeave = () => setDrag(false)
  const onInput = (e) => accept(e.target.files[0])

  async function handleUpload() {
    if (!file) return
    setUploading(true); setError(''); setProgress(10)
    try {
      // Fake smooth progress while waiting for the server
      const tick = setInterval(() => setProgress(p => Math.min(p + 8, 85)), 300)
      const data = await uploadFile(file)
      clearInterval(tick); setProgress(100)
      setTimeout(() => navigate(`/job/${data.job_id}`), 300)
    } catch (e) {
      setError(e.message || 'Upload failed. Is the backend running?')
      setUploading(false); setProgress(0)
    }
  }

  return (
    <main className="upload-page">
      <div className="upload-box">
        <div className="upload-hero">
          <h1>Analyse Your RFP</h1>
          <p>Upload a PDF or DOCX and three independent AI agents will extract Business Analysis, Solution Architecture and Project Management insights — each available as a PDF report the moment it finishes.</p>
        </div>

        <div
          className={`dropzone ${drag ? 'drag-over' : ''}`}
          onClick={() => !uploading && inputRef.current?.click()}
          onDrop={onDrop}
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
        >
          <input ref={inputRef} type="file" accept=".pdf,.docx" onChange={onInput} disabled={uploading} />
          <span className="dropzone-icon">{file ? '📄' : '☁️'}</span>
          {file ? (
            <div className="dropzone-file-name">
              <span>✅</span> <strong>{file.name}</strong>
              <span style={{marginLeft:'auto', fontSize:'11px', opacity:.7}}>{(file.size/1024).toFixed(0)} KB</span>
            </div>
          ) : (
            <>
              <p className="dropzone-text"><strong>Drag &amp; drop</strong> your RFP here</p>
              <p className="dropzone-text">or <strong>click to browse</strong></p>
              <p className="dropzone-hint">Supports PDF and DOCX · Max 50 MB</p>
            </>
          )}
        </div>

        {uploading && (
          <div className="upload-progress" style={{marginTop:16}}>
            <div style={{display:'flex',justifyContent:'space-between',fontSize:12,color:'var(--text-muted)',marginBottom:6}}>
              <span>Uploading…</span><span>{progress}%</span>
            </div>
            <div className="progress-bar-track">
              <div className="progress-bar-fill" style={{width:`${progress}%`}} />
            </div>
          </div>
        )}

        {error && <div className="upload-error">⚠ {error}</div>}

        <button
          className="btn btn-primary"
          style={{width:'100%', marginTop:20, justifyContent:'center', padding:'12px'}}
          disabled={!file || uploading}
          onClick={handleUpload}
        >
          {uploading ? <><span className="spinner" />Uploading…</> : '🚀 Analyse RFP'}
        </button>

        <div style={{marginTop:28, display:'flex', gap:24, justifyContent:'center'}}>
          {[
            ['🧑‍💼','Business Analyst','Objectives, Requirements, Risks'],
            ['🏗️','Solution Architect','Tech Stack, Modules, Architecture'],
            ['📋','Project Manager','Epics, Tasks, Timeline'],
          ].map(([icon, label, sub]) => (
            <div key={label} style={{textAlign:'center', flex:1}}>
              <div style={{fontSize:24, marginBottom:4}}>{icon}</div>
              <div style={{fontSize:12, fontWeight:600, color:'var(--text-primary)'}}>{label}</div>
              <div style={{fontSize:11, color:'var(--text-muted)'}}>{sub}</div>
            </div>
          ))}
        </div>
      </div>
    </main>
  )
}
