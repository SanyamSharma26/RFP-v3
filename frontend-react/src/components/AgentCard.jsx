import { useState } from 'react'
import BAInsights from './BAInsights'
import ArchitectInsights from './ArchitectInsights'
import PMInsights from './PMInsights'

const INSIGHTS_MAP = { ba: BAInsights, architect: ArchitectInsights, pm: PMInsights }

function Badge({ status }) {
  return (
    <span className={`badge badge-${status}`}>
      {status === 'working' && <span className="spinner" style={{width:8,height:8,borderWidth:1.5}} />}
      {status}
    </span>
  )
}

export default function AgentCard({ def, status, output, onDownload, downloading }) {
  const [open, setOpen] = useState(false)
  const isDone    = status === 'done'
  const isWorking = status === 'working'
  const isFailed  = status === 'failed'
  const cardCls   = `agent-card ${isDone ? 'is-done' : isWorking ? 'is-working' : isFailed ? 'is-failed' : ''}`
  const Insights  = INSIGHTS_MAP[def.key]

  // Auto-open when agent finishes
  if (isDone && !open && output) {
    setOpen(true)
  }

  return (
    <div className={cardCls}>
      <div className="agent-card-header" onClick={() => isDone && setOpen(o => !o)}>
        <div className={`agent-card-icon ${def.iconCls}`}>
          {def.icon}
        </div>
        <div className="agent-card-meta">
          <div className="agent-card-title">{def.label}</div>
          <div className="agent-card-desc">
            {isDone ? 'Analysis complete — click to view insights' :
             isWorking ? 'Running analysis…' :
             isFailed ? 'Analysis failed' : 'Waiting to start…'}
          </div>
        </div>
        <div className="agent-card-actions">
          {isDone && (
            <button
              className="btn btn-download"
              style={{fontSize:12,padding:'6px 12px'}}
              onClick={e => { e.stopPropagation(); onDownload() }}
              disabled={downloading}
            >
              {downloading ? <><span className="spinner"/>…</> : '⬇ PDF'}
            </button>
          )}
          <Badge status={status} />
          {isDone && (
            <span style={{color:'var(--text-muted)',fontSize:12,marginLeft:2}}>
              {open ? '▾' : '▸'}
            </span>
          )}
        </div>
      </div>

      {isDone && open && output && (
        <div className="agent-card-body">
          <Insights data={output} />
        </div>
      )}

      {(isWorking || (!isDone && !isFailed)) && status === 'waiting' && (
        <div className="agent-card-body" style={{padding:'16px 22px'}}>
          <div style={{display:'flex',alignItems:'center',gap:10,color:'var(--text-muted)',fontSize:13}}>
            <span>🔒</span> Results will appear here once the agent finishes
          </div>
        </div>
      )}

      {isWorking && (
        <div className="agent-card-body" style={{padding:'16px 22px'}}>
          <div style={{display:'flex',alignItems:'center',gap:10,color:'var(--working)',fontSize:13}}>
            <span className="spinner" style={{color:'var(--working)'}} />
            Agent is actively analysing the RFP — results will unlock when complete
          </div>
        </div>
      )}

      {isFailed && (
        <div className="agent-card-body" style={{padding:'16px 22px'}}>
          <div style={{color:'var(--failed)',fontSize:13}}>
            ❌ This agent encountered an error. Check the backend logs for details.
          </div>
        </div>
      )}
    </div>
  )
}
