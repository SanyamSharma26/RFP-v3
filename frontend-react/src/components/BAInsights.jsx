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

function riskPill(severity) {
  const s = (severity || '').toLowerCase()
  return <span className={`pill-${s === 'high' ? 'high' : s === 'medium' ? 'medium' : 'low'}`}>{severity || '—'}</span>
}

export default function BAInsights({ data }) {
  return (
    <div>
      <Section title="⚙️ Functional Requirements">
        <List items={data.functional_requirements} />
      </Section>
      <Section title="🔒 Non-Functional Requirements">
        <List items={data.non_functional_requirements} />
      </Section>
      <Section title="🧑‍💻 User Stories">
        <List items={data.user_stories} />
      </Section>
      <Section title="💡 Assumptions">
        <List items={data.assumptions} />
      </Section>
      <Section title="⚠️ Risks">
        {!data.risks?.length ? (
          <div style={{fontSize:12,color:'var(--text-muted)'}}>None extracted.</div>
        ) : (
          data.risks.map((r, i) => (
            <div key={i} className="risk-item">
              <div className="risk-item-header">
                {riskPill(r.severity)}
                <span className="risk-id">[{r.id}]</span>
                <span className="risk-desc">{r.description}</span>
              </div>
              <div className="risk-mitigation">Mitigation: {r.mitigation}</div>
            </div>
          ))
        )}
      </Section>
    </div>
  )
}
