function Section({ title, children }) {
  return (
    <div className="insight-section">
      <h4>{title}</h4>
      {children}
    </div>
  )
}

function List({ items }) {
  if (!items?.length) return <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
  return (
    <div className="insight-list">
      {items.map((item, i) => <div key={i} className="insight-item">{item}</div>)}
    </div>
  )
}

function complexityPill(c) {
  const s = (c || '').toLowerCase()
  const cls = s === 'high' ? 'pill-high' : s === 'medium' ? 'pill-medium' : 'pill-low'
  return <span className={cls}>{c || '—'}</span>
}

export default function ArchitectInsights({ data }) {
  const stack = data.tech_stack || {}

  return (
    <div>
      <Section title="🏛️ Architecture Overview">
        <div className="insight-prose">{data.architecture_overview || '—'}</div>
      </Section>

      <Section title="🛠️ Tech Stack">
        {!Object.keys(stack).length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          <div className="stack-grid">
            {Object.entries(stack).map(([k, v]) => (
              <div key={k} className="stack-item">
                <div className="stack-key">{k}</div>
                <div className="stack-val">{v}</div>
              </div>
            ))}
          </div>
        )}
      </Section>

      <Section title="📦 Modules">
        {!data.modules?.length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          data.modules.map((m, i) => (
            <div key={i} className="module-item">
              <div className="module-name" style={{display:'flex',alignItems:'center',gap:8}}>
                {complexityPill(m.complexity)} {m.name}
              </div>
              <div className="module-desc">{m.description}</div>
              {m.complexity_rationale && (
                <div className="module-rationale">Rationale: {m.complexity_rationale}</div>
              )}
            </div>
          ))
        )}
      </Section>

      <Section title="🔗 Integration Notes">
        <List items={data.integration_notes} />
      </Section>
    </div>
  )
}
