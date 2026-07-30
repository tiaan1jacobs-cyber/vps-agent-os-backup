import { createContext, useContext, useEffect, useMemo, useReducer } from 'react'
import { fetchApprovals, fetchExecutions, fetchSystem, persistApproval } from '../api/client'
import { latestApprovalBatch } from '../lib/approvalBatch'

const ContentContext = createContext(null)

const initialState = {
  loading: true,
  approvals: [],
  executions: [],
  system: null,
  activity: [],
  apiError: null,
}

const nowISO = () => new Date().toISOString()

function withActivity(state, entry) {
  return [{ id: `act_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`, at: nowISO(), ...entry }, ...state.activity].slice(0, 60)
}

// All updates are immutable — approvals are re-created, never mutated.
function updateApproval(approvals, workflowId, patch) {
  return approvals.map((a) =>
    a.workflow_id === workflowId ? { ...a, ...patch, updated_at: nowISO() } : a
  )
}

function appendNote(approvals, workflowId, note) {
  return approvals.map((a) =>
    a.workflow_id === workflowId
      ? { ...a, notes: [...a.notes, { ...note, at: nowISO() }], updated_at: nowISO() }
      : a
  )
}

function reducer(state, action) {
  switch (action.type) {
    case 'HYDRATE':
      return { ...state, loading: false, ...action.payload }

    case 'API_ERROR':
      return { ...state, loading: false, apiError: action.error }

    case 'APPROVE': {
      const { workflowId, scheduledFor } = action
      const status = scheduledFor ? 'scheduled' : 'approved'
      const item = state.approvals.find((a) => a.workflow_id === workflowId)
      return {
        ...state,
        approvals: updateApproval(state.approvals, workflowId, { status, scheduled_for: scheduledFor ?? null }),
        activity: withActivity(state, {
          kind: status,
          text: scheduledFor
            ? `You approved and scheduled “${item?.asset_name}”`
            : `You approved “${item?.asset_name}”`,
        }),
      }
    }

    case 'REJECT': {
      const { workflowId, note } = action
      const item = state.approvals.find((a) => a.workflow_id === workflowId)
      let approvals = updateApproval(state.approvals, workflowId, { status: 'rejected', scheduled_for: null })
      if (note) approvals = appendNote(approvals, workflowId, { author: 'You', text: note })
      return {
        ...state,
        approvals,
        activity: withActivity(state, { kind: 'rejected', text: `You rejected “${item?.asset_name}”` }),
      }
    }

    case 'REQUEST_CHANGES': {
      const { workflowId, note } = action
      const item = state.approvals.find((a) => a.workflow_id === workflowId)
      let approvals = updateApproval(state.approvals, workflowId, { status: 'draft', scheduled_for: null })
      if (note) approvals = appendNote(approvals, workflowId, { author: 'You', text: note })
      return {
        ...state,
        approvals,
        activity: withActivity(state, {
          kind: 'draft',
          text: `You sent “${item?.asset_name}” back to Dave for changes`,
        }),
      }
    }

    case 'SET_SCHEDULE': {
      const { workflowId, scheduledFor } = action
      const item = state.approvals.find((a) => a.workflow_id === workflowId)
      const status = scheduledFor ? 'scheduled' : 'approved'
      return {
        ...state,
        approvals: updateApproval(state.approvals, workflowId, { status, scheduled_for: scheduledFor }),
        activity: withActivity(state, {
          kind: 'scheduled',
          text: scheduledFor
            ? `“${item?.asset_name}” rescheduled`
            : `“${item?.asset_name}” unscheduled — back to approved`,
        }),
      }
    }

    case 'ADD_NOTE': {
      const { workflowId, author, text } = action
      return { ...state, approvals: appendNote(state.approvals, workflowId, { author, text }) }
    }

    case 'EDIT_CAPTION': {
      const { workflowId, caption, revision } = action
      return {
        ...state,
        approvals: updateApproval(state.approvals, workflowId, {
          caption,
          caption_revision: revision,
          caption_history: revision ? [...(state.approvals.find((item) => item.workflow_id === workflowId)?.caption_history || []), revision] : undefined,
        }),
      }
    }

    default:
      return state
  }
}

export function ContentProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, initialState)

  useEffect(() => {
    let alive = true
    Promise.all([fetchApprovals(), fetchExecutions(), fetchSystem()]).then(
      ([approvals, executions, system]) => {
        if (!alive) return
        dispatch({
          type: 'HYDRATE',
          payload: {
            approvals,
            executions,
            system,
            activity: [
              { id: 'act_seed_1', at: system?.dave?.last_run, kind: 'review', text: 'Dave prepared 4 new items for review' },
              { id: 'act_seed_2', at: executions[4]?.executed_at, kind: 'posted', text: 'Dry-run preflight passed for 2 scheduled posts' },
              { id: 'act_seed_3', at: executions[3]?.executed_at, kind: 'blocked', text: 'TikTok publish blocked — token expired' },
              { id: 'act_seed_4', at: executions[2]?.executed_at, kind: 'failed', text: 'Story upload failed for “Horizon Sport — Teaser Story”' },
              { id: 'act_seed_5', at: executions[1]?.executed_at, kind: 'posted', text: '“Pacific Aviator — Review Screenshot” posted to Instagram' },
            ].filter((a) => a.at),
          },
        })
      },
    ).catch((error) => {
      if (!alive) return
      dispatch({ type: 'API_ERROR', error: error instanceof Error ? error.message : String(error) })
    })
    return () => {
      alive = false
    }
  }, [])

  const actions = useMemo(
    () => ({
      approve(workflowId, scheduledFor) {
        return persistApproval(workflowId, { status: scheduledFor ? 'scheduled' : 'approved', scheduled_for: scheduledFor ?? null }).then(() => {
          dispatch({ type: 'APPROVE', workflowId, scheduledFor })
        })
      },
      reject(workflowId, note, feedbackTags = []) {
        return persistApproval(workflowId, { status: 'rejected', note, feedback_tags: feedbackTags }).then(() => {
          dispatch({ type: 'REJECT', workflowId, note })
        })
      },
      requestChanges(workflowId, note, feedbackTags = []) {
        return persistApproval(workflowId, { status: 'draft', note, feedback_tags: feedbackTags }).then(() => {
          dispatch({ type: 'REQUEST_CHANGES', workflowId, note })
        })
      },
      setSchedule(workflowId, scheduledFor) {
        return persistApproval(workflowId, { scheduled_for: scheduledFor }).then(() => {
          dispatch({ type: 'SET_SCHEDULE', workflowId, scheduledFor })
        })
      },
      addNote(workflowId, author, text) {
        return persistApproval(workflowId, { note: text }).then(() => {
          dispatch({ type: 'ADD_NOTE', workflowId, author, text })
        })
      },
      editCaption(workflowId, caption) {
        return persistApproval(workflowId, { caption, author: 'You' }).then((saved) => {
          dispatch({ type: 'EDIT_CAPTION', workflowId, caption, revision: saved.caption_revision })
          return saved
        })
      },
    }),
    []
  )

  const currentApprovals = useMemo(() => latestApprovalBatch(state.approvals), [state.approvals])
  const value = useMemo(() => ({ ...state, currentApprovals, actions }), [state, currentApprovals, actions])
  return <ContentContext.Provider value={value}>{children}</ContentContext.Provider>
}

export function useContent() {
  const ctx = useContext(ContentContext)
  if (!ctx) throw new Error('useContent must be used inside <ContentProvider>')
  return ctx
}
