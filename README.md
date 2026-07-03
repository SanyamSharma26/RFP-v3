# RFP Intelligence Platform

Upload an RFP (PDF or DOCX) and three independent AI agents analyse it in sequence, each producing structured insights and a downloadable PDF report — available **progressively** as each agent finishes, with a live real-time feed showing every step.

| Layer | Technology |
|---|---|
| **Backend** | FastAPI · LangGraph (pipeline) · LangChain (agents) |
| **Primary frontend** | React 18 + Vite (Ocean Mist light theme) |
| **LLM** | Gemini (`gemini-3.5-flash` primary · `gemini-3.1-flash-lite` fallback) |
| **Embeddings** | Gemini `models/gemini-embedding-001` |
| **Vector store** | ChromaDB (ephemeral, in-memory per job) |
| **Storage** | JSON files on disk (no database) |

---

## Architecture

```
Upload → ingestion → [BA cooldown] → business_analyst
                                   → [Architect cooldown] → solution_architect
                                                          → [PM cooldown] → project_manager
                                                                          → cleanup → DONE
```

- The RFP is parsed, chunked, and embedded **exactly once** (ingestion). The resulting in-memory Chroma index is **read-only and shared** across all agents.
- Agents are **completely independent** — no agent sees another agent's output. Each queries the original RFP only.
- Execution is **sequential** to avoid Gemini per-minute rate-limit contention.
- A **60-second cooldown** runs between each agent (visible as a live countdown in the UI).
- Each agent is **genuinely agentic** (`create_agent` from LangChain): the model decides what to search, how many times, and when it has enough information.
- **Resilience:** On 503/504/read-timeout, the system retries once with the fallback model (`FALLBACK_LLM_MODEL`). PM synthesis timeout is 300 s (5 min) to handle the heavier structured output.

---

## Agent Output Schemas

| Agent | Fields |
|---|---|
| **Business Analyst** | `business_objectives` · `stakeholders` · `functional_requirements` · `non_functional_requirements` · `performance_metrics` · `constraints` · `assumptions` · `risks` |
| **Solution Architect** | `architecture_overview` · `tech_stack` · `modules` · `integration_notes` |
| **Project Manager** | `scope_summary` · `epics` · `tasks` · `milestones` · `timeline_weeks` |

---

## PDF Reports

Each completed agent produces a downloadable PDF immediately — no need to wait for all three:

| PDF | Available when | Download location |
|---|---|---|
| Business Analyst Report | BA agent finishes | BA agent card → ⬇ PDF |
| Solution Architect Report | Architect agent finishes | Architect card → ⬇ PDF |
| Project Manager Report | PM agent finishes | PM card → ⬇ PDF |
| Combined Package (all 3) | All agents complete | Bottom of results page |

---

## Run

### Backend

```powershell
cd backend
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # fill in GOOGLE_API_KEY
uvicorn app.main:app            # → http://localhost:8000
```

Get an API key at https://aistudio.google.com.  
Model names are in `.env` — swap without touching code:

```env
LLM_MODEL=gemini-3.5-flash
FALLBACK_LLM_MODEL=gemini-3.1-flash-lite
EMBEDDING_MODEL=models/gemini-embedding-001
```

### React Frontend

```powershell
cd frontend-react
npm install
npm run dev        # → http://localhost:5173
```

In dev mode all `/rfp/*` requests are **proxied through Vite** to port 8000, so no CORS issues.  
`frontend-react/.env` is pre-configured (`VITE_API_URL=http://localhost:8000`) for production builds.

**React UI features:**
- 🔴 **Live feed panel** — every ingestion step (parse → chunk → embed → index) and every agent step (cooldown countdown, searches, synthesising, done) streams via SSE in real time
- ⚡ **Progressive results** — each agent card unlocks with inline insights + PDF download button the moment that agent finishes
- ⏳ **Cooldown countdown** — rate-limit cooldowns tick every 10 s so you can see exactly what's happening
- 📦 **Combined PDF** — appears at the bottom only when all 3 agents are complete
- 🎨 **Ocean Mist theme** — light blue-gray (`#eef4ff`) base, azure/teal accent, white cards

---

## API Reference

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/rfp/upload` | Upload RFP (PDF/DOCX) → `{job_id}`. Returns immediately; pipeline runs in background. |
| `GET` | `/rfp/{id}/status` | Overall status + per-agent status + steps array |
| `GET` | `/rfp/{id}/result` | Structured outputs for all 3 agents (partial — returns whatever is ready) |
| `GET` | `/rfp/{id}/events` | **SSE stream** — emits `step`, `status`, and `done` events in real time |
| `GET` | `/rfp/{id}/download` | Combined delivery-package PDF (requires all 3 agents done) |
| `GET` | `/rfp/{id}/download/ba` | Business Analyst report PDF (requires BA done) |
| `GET` | `/rfp/{id}/download/architect` | Solution Architect report PDF (requires Architect done) |
| `GET` | `/rfp/{id}/download/pm` | Project Manager report PDF (requires PM done) |

**Status values:** `pending` · `processing` · `complete` · `failed`  
**Agent status values:** `waiting` · `working` · `done` · `failed`  
**Ingestion status values:** `waiting` · `working` · `done` · `failed`

Individual agent PDFs return `409` if that agent has not finished yet.  
Unsupported file types return `400`.

---

## SSE Event Schema

Events are emitted on `GET /rfp/{id}/events`:

```
event: step
data: {"agent": "ingestion"|"ba"|"architect"|"pm", "action": "...", "result": "...", "ts": "..."}

event: status
data: {"status": "...", "ingestion_status": "...", "ba_status": "...", "architect_status": "...", "pm_status": "..."}

event: done
data: {"status": "complete"|"failed"|"timeout", "error": null|"..."}
```

---

## Storage

Jobs are stored as JSON on disk at `backend/data/rfp_jobs/<job_id>.json`, with every write guarded by a file lock. No database or external services required beyond the Gemini API.

---

## Notes

- A valid `GOOGLE_API_KEY` is required — without it, ingestion fails and the job is marked `failed`.
- If the venv was copied from another directory, launcher scripts may need re-generation: `python -m pip install --force-reinstall uvicorn`.
- Phase 2 (not built): Resource Manager + Delivery Review (Go/No-Go) agents.
