import { useState, useEffect, useRef, useCallback } from 'react'
import { useParams, Link } from 'react-router-dom'
import { subscribeEvents, getResult, downloadPdf, triggerDownload } from '../api/client'
import LiveFeed from '../components/LiveFeed'
import AgentCard from '../components/AgentCard'

const AGENT_DEFS = [
  { key: 'ba',        label: 'Business Analyst',    icon: '🧑‍💼', iconCls: 'icon-ba',        dotCls: 'step-dot-ba' },
  { key: 'architect', label: 'Solution Architect',  icon: '🏗️',  iconCls: 'icon-architect', dotCls: 'step-dot-architect' },
  { key: 'pm',        label: 'Project Manager',     icon: '📋',  iconCls: 'icon-pm',        dotCls: 'step-dot-pm' },
]

export default function JobPage() {
  const { id } = useParams()

  const [steps, setSteps]               = useState([])
  const [statuses, setStatuses]         = useState({
    status: 'pending', ingestion_status: 'waiting',
    ba_status: 'waiting', architect_status: 'waiting', pm_status: 'waiting',
  })
  const [result, setResult]             = useState(null)
  const [downloading, setDownloading]   = useState({})

  // Track which agents we've already fetched the result for to avoid redundant calls
  const fetchedRef = useRef(new Set())

  const fetchResult = useCallback(async () => {
    try {
      const data = await getResult(id)
      setResult(data)
    } catch {}
  }, [id])

  useEffect(() => {
    // Initial fetch in case job already has results
    fetchResult()

    const unsub = subscribeEvents(id, {
      onStep: (step) => setSteps(prev => [...prev, step]),
      onStatus: async (snap) => {
        setStatuses(snap)
        // Fetch result whenever any agent newly finishes
        const agents = ['ba', 'architect', 'pm']
        const anyNew = agents.some(
          a => snap[`${a}_status`] === 'done' && !fetchedRef.current.has(a)
        )
        if (anyNew) {
          agents.forEach(a => { if (snap[`${a}_status`] === 'done') fetchedRef.current.add(a) })
          await fetchResult()
        }
      },
      onDone: async () => {
        await fetchResult()
      },
      onError: () => {},
    })
    return unsub
  }, [id, fetchResult])

  async function handleDownload(type, filename) {
    setDownloading(d => ({ ...d, [type]: true }))
    try {
      const blob = await downloadPdf(id, type)
      triggerDownload(blob, filename)
    } catch (e) {
      alert(`Download failed: ${e.message}`)
    } finally {
      setDownloading(d => ({ ...d, [type]: false }))
    }
  }

  const stem = result?.original_filename?.replace(/\.[^.]+$/, '') || 'rfp'
  const allDone = statuses.status === 'complete'

  return (
    <div className="job-page">
      <div className="job-layout">
        {/* ── Left: Live Feed ── */}
        <LiveFeed
          steps={steps}
          statuses={statuses}
          agentDefs={AGENT_DEFS}
        />

        {/* ── Right: Results ── */}
        <div className="results-panel">
          <div className="results-header">
            <h2>Analysis Results</h2>
            {result?.original_filename && (
              <div className="filename-chip">
                <span>📄</span> {result.original_filename}
              </div>
            )}
          </div>

          {allDone && (
            <div className="complete-banner">
              <span>🎉</span> All three agents have completed their analysis
            </div>
          )}

          <div className="agent-cards">
            {AGENT_DEFS.map(def => (
              <AgentCard
                key={def.key}
                def={def}
                status={statuses[`${def.key}_status`]}
                output={result?.[`${def.key}_output`]}
                onDownload={() => handleDownload(
                  `/${def.key}`,
                  `${stem}_${def.key}_report.pdf`
                )}
                downloading={downloading[`/${def.key}`]}
              />
            ))}
          </div>

          {allDone && (
            <div className="combined-section">
              <h3>📦 Complete Delivery Package</h3>
              <p>All three reports compiled into a single PDF — ready to share with your team.</p>
              <button
                className="btn btn-combined"
                onClick={() => handleDownload('', `${stem}_delivery_package.pdf`)}
                disabled={downloading['']}
              >
                {downloading[''] ? <><span className="spinner" /> Preparing…</> : '⬇ Download Combined PDF'}
              </button>
            </div>
          )}

          <div style={{textAlign:'center', paddingTop:8}}>
            <Link to="/" className="btn btn-ghost" style={{fontSize:12}}>
              ← Upload another RFP
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
