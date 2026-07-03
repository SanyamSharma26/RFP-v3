import { useMemo, useState } from 'react'

const PHASE_META = {
  ingestion: { label: 'Ingestion',         color: '#2d7bf4', dotCls: 'step-dot-ingestion' },
  ba:        { label: 'Business Analyst',   color: '#a78bfa', dotCls: 'step-dot-ba' },
  architect: { label: 'Solution Architect', color: '#34d399', dotCls: 'step-dot-architect' },
  pm:        { label: 'Project Manager',    color: '#fb923c', dotCls: 'step-dot-pm' },
}

const PHASE_ORDER = ['ingestion', 'ba', 'architect', 'pm']

function formatTs(ts) {
  if (!ts) return ''
  try { return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) }
  catch { return '' }
}

function phaseStatus(key, statuses) {
  if (key === 'ingestion') return statuses.ingestion_status || 'waiting'
  return statuses[`${key}_status`] || 'waiting'
}

function StatusDot({ status }) {
  if (status === 'working') return <span className="spinner" style={{ width: 10, height: 10, borderWidth: 1.5 }} />
  if (status === 'done')    return <span style={{ color: 'var(--done)', fontSize: 11 }}>✓</span>
  if (status === 'failed')  return <span style={{ color: 'var(--failed)', fontSize: 11 }}>✗</span>
  return <span style={{ width: 10, height: 10, borderRadius: '50%', background: 'var(--border)', display: 'inline-block' }} />
}

function PhaseGroup({ phaseKey, steps, statuses, defaultOpen }) {
  const meta = PHASE_META[phaseKey]
  const status = phaseStatus(phaseKey, statuses)
  const [open, setOpen] = useState(defaultOpen ?? true)

  if (steps.length === 0 && status === 'waiting') return null

  return (
    <div className="phase-group">
      <div className="phase-header" onClick={() => setOpen(o => !o)}>
        <StatusDot status={status} />
        <span style={{ color: meta.color, flex: 1 }}>{meta.label}</span>
        <span style={{ fontSize: 10, opacity: .5 }}>{open ? '▾' : '▸'}</span>
      </div>

      {open && (
        <div className="phase-steps">
          {steps.length === 0 ? (
            <div style={{ padding: '4px 10px', fontSize: 12, color: 'var(--text-muted)' }}>
              {status === 'working' ? 'Working…' : 'Waiting…'}
            </div>
          ) : (
            steps.map((s, i) => (
              <div key={i} className="step-item">
                <span className={`step-dot ${meta.dotCls}`} />
                <div>
                  <div className="step-text">{s.result}</div>
                  <div className="step-ts">{formatTs(s.ts)}</div>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  )
}

export default function LiveFeed({ steps, statuses }) {
  const grouped = useMemo(() => {
    const g = {}
    PHASE_ORDER.forEach(k => { g[k] = [] })
    steps.forEach(s => {
      const key = s.agent || 'ingestion'
      if (g[key]) g[key].push(s)
    })
    return g
  }, [steps])

  const overallStatus = statuses.status

  return (
    <aside className="feed-panel">
      <div className="feed-header">
        <div style={{ fontSize: 11, fontWeight: 600, letterSpacing: '.4px', textTransform: 'uppercase', color: 'var(--text-muted)' }}>Live Activity</div>
        <div className="feed-title-row">
          {overallStatus === 'complete' && <span style={{ color: 'var(--done)' }}>✓</span>}
          {overallStatus === 'processing' && <span className="spinner" style={{ color: 'var(--working)' }} />}
          {overallStatus === 'failed' && <span style={{ color: 'var(--failed)' }}>✗</span>}
          <span>
            {overallStatus === 'complete' ? 'Analysis complete' :
             overallStatus === 'failed'   ? 'Analysis failed'  :
             overallStatus === 'processing' ? 'Running…'       : 'Waiting to start…'}
          </span>
        </div>
      </div>

      <div className="feed-phases">
        {steps.length === 0 ? (
          <div className="feed-empty">
            <div style={{ fontSize: 28, marginBottom: 8 }}>⏳</div>
            Pipeline is starting up…
          </div>
        ) : (
          PHASE_ORDER.map(key => (
            <PhaseGroup
              key={key}
              phaseKey={key}
              steps={grouped[key]}
              statuses={statuses}
              defaultOpen={true}
            />
          ))
        )}
      </div>
    </aside>
  )
}
