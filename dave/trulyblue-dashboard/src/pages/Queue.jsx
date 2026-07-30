import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useContent } from '../store/ContentContext'
import { useToast } from '../store/ToastContext'
import PageHeader from '../components/layout/PageHeader'
import StatusBadge from '../components/ui/StatusBadge'
import Thumb from '../components/ui/Thumb'
import EmptyState from '../components/ui/EmptyState'
import ScheduleField from '../components/ui/ScheduleField'
import { dayKey, dayHeading, formatTime, relativeTime } from '../lib/format'

// Approved-but-unscheduled items + the scheduled timeline grouped by day.
export default function Queue() {
  const { approvals, actions, loading } = useContent()
  const toast = useToast()
  const [editing, setEditing] = useState(null) // workflow_id being rescheduled

  const approved = approvals.filter((a) => a.status === 'approved')
  const scheduled = useMemo(
    () =>
      approvals
        .filter((a) => a.status === 'scheduled' && a.scheduled_for)
        .sort((a, b) => new Date(a.scheduled_for) - new Date(b.scheduled_for)),
    [approvals]
  )

  const byDay = useMemo(() => {
    const groups = new Map()
    for (const item of scheduled) {
      const key = dayKey(item.scheduled_for)
      if (!groups.has(key)) groups.set(key, [])
      groups.get(key).push(item)
    }
    return [...groups.entries()]
  }, [scheduled])

  if (loading) return null

  return (
    <>
      <PageHeader
        title="Queue & Schedule"
        subtitle="What's approved, what's queued, and exactly when it goes out."
      />

      {/* Approved, waiting for a slot */}
      {approved.length > 0 && (
        <section className="panel rise" style={{ marginBottom: 24 }}>
          <div className="panel-head">
            <h3>Approved — needs a time slot</h3>
            <span className="mono faint">{approved.length} item(s)</span>
          </div>
          <div className="row-list">
            {approved.map((a) => (
              <div key={a.workflow_id} className="row-item">
                <Thumb item={a} />
                <div className="row-main">
                  <div className="row-title">{a.asset_name}</div>
                  <div className="row-sub">
                    {a.post_type} · suggested window: {a.posting_window}
                  </div>
                </div>
                <div className="row-end" style={{ minWidth: 250 }}>
                  <ScheduleField
                    value={null}
                    label="Pick a time"
                    onChange={(v) => {
                      if (!v) return
                      actions.setSchedule(a.workflow_id, v)
                      toast.push(`Scheduled — ${a.asset_name}`, 'success')
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Scheduled timeline */}
      {byDay.length === 0 ? (
        <div className="panel rise">
          <EmptyState
            icon="📅"
            title="The queue is empty"
            text="Approve content and give it a time slot — it will appear here as a day-by-day timeline."
            action={
              <Link to="/approvals" className="btn btn-primary">
                Go to approvals
              </Link>
            }
          />
        </div>
      ) : (
        byDay.map(([day, items]) => (
          <div key={day} className="day-group rise">
            <div className="day-heading">
              <h3>{dayHeading(day)}</h3>
              <span className="mono">{day}</span>
              <span className="faint" style={{ fontSize: 12.5 }}>
                · {items.length} post{items.length > 1 ? 's' : ''}
              </span>
            </div>
            {items.map((item) => (
              <div key={item.workflow_id} className="panel queue-item">
                <div className="queue-time">
                  {formatTime(item.scheduled_for)}
                  <span className="ampm">{relativeTime(item.scheduled_for)}</span>
                </div>
                <Thumb item={item} size={64} />
                <div className="queue-main">
                  <div className="row-title" style={{ fontSize: 14.5 }}>
                    {item.asset_name}
                  </div>
                  <div className="row-sub">
                    {item.post_type} · Instagram · {item.workflow_id}
                  </div>
                  {editing === item.workflow_id && (
                    <div style={{ marginTop: 10, maxWidth: 320 }}>
                      <ScheduleField
                        value={item.scheduled_for}
                        label="New time"
                        onChange={(v) => {
                          actions.setSchedule(item.workflow_id, v)
                          toast.push(v ? 'Rescheduled' : 'Unscheduled', 'info')
                          setEditing(null)
                        }}
                      />
                    </div>
                  )}
                </div>
                <div className="queue-actions">
                  <StatusBadge status={item.status} />
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => setEditing(editing === item.workflow_id ? null : item.workflow_id)}
                  >
                    {editing === item.workflow_id ? 'Close' : 'Reschedule'}
                  </button>
                  <button
                    className="btn btn-ghost btn-sm"
                    onClick={() => {
                      actions.setSchedule(item.workflow_id, null)
                      toast.push(`Unscheduled — back to approved`, 'warn')
                    }}
                  >
                    Unschedule
                  </button>
                </div>
              </div>
            ))}
          </div>
        ))
      )}
    </>
  )
}
