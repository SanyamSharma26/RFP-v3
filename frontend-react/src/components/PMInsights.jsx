function Section({ title, children }) {
  return (
    <div className="insight-section">
      <h4>{title}</h4>
      {children}
    </div>
  )
}

export default function PMInsights({ data }) {
  return (
    <div>
      <Section title="📋 Scope Summary">
        <div className="insight-prose">{data.scope_summary || '—'}</div>
      </Section>

      <Section title="🗂️ Epics">
        {!data.epics?.length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          data.epics.map((e, i) => (
            <div key={i} className="timeline-row">
              <span className="timeline-id">{e.id}</span>
              <div className="timeline-content">
                <div className="timeline-title">{e.title}</div>
                <div className="timeline-detail">{e.description}</div>
              </div>
            </div>
          ))
        )}
      </Section>

      <Section title="✅ Tasks">
        {!data.tasks?.length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          data.tasks.map((t, i) => (
            <div key={i} className="timeline-row">
              <span className="timeline-id">{t.id}</span>
              <div className="timeline-content">
                <div className="timeline-title">{t.title}</div>
                <div className="timeline-detail">
                  Epic: {t.epic_id} · {t.estimated_days} day{t.estimated_days !== 1 ? 's' : ''}
                </div>
              </div>
            </div>
          ))
        )}
      </Section>

      <Section title="🚩 Milestones">
        {!data.milestones?.length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          data.milestones.map((m, i) => (
            <div key={i} className="timeline-row">
              <span className="timeline-id">{m.id}</span>
              <div className="timeline-content">
                <div className="timeline-title">{m.title}</div>
                <div className="timeline-detail">Target: {m.target_date}</div>
              </div>
            </div>
          ))
        )}
      </Section>

      <div className="card" style={{display:'flex',alignItems:'center',gap:12,marginTop:8}}>
        <span style={{fontSize:24}}>⏱</span>
        <div>
          <div style={{fontSize:12,color:'var(--text-muted)',fontWeight:600,textTransform:'uppercase',letterSpacing:'.4px'}}>Estimated Timeline</div>
          <div style={{fontSize:20,fontWeight:700,color:'var(--text-primary)'}}>{data.timeline_weeks || 0} weeks</div>
        </div>
      </div>
    </div>
  )
}
