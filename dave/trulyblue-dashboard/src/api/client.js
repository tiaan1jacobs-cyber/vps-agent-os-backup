// API layer — the only file that knows where data comes from.
//
// The production dashboard reads the real FastAPI backend. Sample data is only
// available when VITE_USE_BACKEND=false; backend failures must be visible and
// must never look like real approval state.
//
//   GET    /api/approvals            -> Approval[]
//   PATCH  /api/approvals/{wf_id}    -> Approval   (status, scheduled_for, notes)
//   GET    /api/executions           -> Execution[]
//   GET    /api/system               -> SystemStatus
//
import { seedApprovals } from '../data/seedApprovals'
import { seedExecutions, seedSystem } from '../data/seedExecutions'

const USE_BACKEND = import.meta.env.VITE_USE_BACKEND !== 'false'
const BASE = '/api'

async function get(path, fallback) {
  if (!USE_BACKEND) return fallback
  const res = await fetch(`${BASE}${path}`)
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`)
  return await res.json()
}

export async function fetchApprovals() {
  return get('/approvals', seedApprovals)
}

export async function fetchExecutions() {
  return get('/executions', seedExecutions)
}

export async function fetchSystem() {
  return get('/system', seedSystem)
}

export async function fetchAgentFlow() {
  return get('/agent-flow', {
    headline: 'Dave visual worker chain',
    simple_model: 'Each agent writes a file. The next agent reads that file as its input.',
    background_model: {
      simple_explanation: 'Hermes is the runner in the background. Dave is the set of workers and rules inside this TrulyBlue OS.',
      scheduler_missing: 'Start the FastAPI backend to see live worker outputs.',
    },
    agents: [],
    prompt_controls: [],
  })
}

export async function fetchControlRoom() {
  return get('/control-room', { config: {}, rules: {}, workers: [] })
}

export async function savePromptDraft(worker, text) {
  const res = await fetch(`${BASE}/control-room/prompts/${encodeURIComponent(worker)}/draft`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, author: 'You' }),
  })
  if (!res.ok) throw new Error(`POST prompt draft -> ${res.status}`)
  return res.json()
}

export async function activatePrompt(worker, version) {
  const res = await fetch(`${BASE}/control-room/prompts/${encodeURIComponent(worker)}/activate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ version }),
  })
  if (!res.ok) throw new Error(`POST prompt activation -> ${res.status}`)
  return res.json()
}

export async function runDraftCycle(limit = 5) {
  if (!USE_BACKEND) {
    return { status: 'mock', message: 'Backend is disabled; no local Dave run happened.' }
  }
  const res = await fetch(`${BASE}/run/draft-cycle?limit=${encodeURIComponent(limit)}`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error(`POST /run/draft-cycle -> ${res.status}`)
  return res.json()
}

export async function talkToDave(message) {
  if (!USE_BACKEND) {
    return {
      speaker: 'Dave',
      received: message,
      reply: 'Mock mode: connect the backend so I can read the real Dave system state.',
      system_summary: { publish_mode: 'dry_run', approval_counts: {}, agent_count: 0, prompt_controls: [] },
      suggested_actions: [],
    }
  }
  const res = await fetch(`${BASE}/dave-chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message }),
  })
  if (!res.ok) throw new Error(`POST /dave-chat -> ${res.status}`)
  return res.json()
}

export async function persistApproval(workflowId, patch) {
  if (!USE_BACKEND) return
  const res = await fetch(`${BASE}/approvals/${encodeURIComponent(workflowId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  })
  if (!res.ok) {
    let detail = ''
    try {
      const body = await res.json()
      detail = body.detail ? `: ${body.detail}` : ''
    } catch (_) {
      // Keep the HTTP status as the useful error when the body is not JSON.
    }
    throw new Error(`PATCH /approvals/${workflowId} -> ${res.status}${detail}`)
  }
  return res.json()
}
