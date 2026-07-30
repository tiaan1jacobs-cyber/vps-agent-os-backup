import { Link, useNavigate } from 'react-router-dom'
import { useContent } from '../store/ContentContext'
import { useToast } from '../store/ToastContext'
import PageHeader from '../components/layout/PageHeader'
import StatCard from '../components/ui/StatCard'
import StatusBadge from '../components/ui/StatusBadge'
import Thumb from '../components/ui/Thumb'
import { formatDateTime, formatTime, relativeTime, isToday } from '../lib/format'
import { IconArrowRight } from '../components/ui/Icons'

const ACTIVITY_COLORS = {
  review: 'var(--amber)',
  approved: 'var(--green)',
  scheduled: 'var(--blue-bright)',
  posted: 'var(--green)',
  failed: 'var(--red)',
  blocked: 'var(--orange)',
  rejected: 'var(--red)',
  draft: 'var(--violet)',
}

export default function Dashboard() {
  const { approvals, executions, system, activity, loading } = useContent()
  const toast = useToast()
  const navigate = useNavigate()

  if (loading) return null

  const byStatus = (s) => approvals.filter((a) => a.status === s)
  const pending = byStatus('review')
  const scheduled = byStatus('scheduled').sort(
    (a, b) => new Date(a.scheduled_for) - new Date(b.scheduled_for)
  )
  const postedLive = executions.filter((e) => e.status === 'posted' && e.publish_mode === 'live')
  const failedOrBlocked = executions.filter((e) => e.status === 'failed' || e.status === 'blocked')

  const todayFromDave = approvals.filter(
    (a) => isToday(a.created_at) || isToday(a.updated_at)
  )
  const nextPost = scheduled[0]
  const recentOutcomes = [...executions]
    .sort((a, b) => new Date(b.executed_at) - new Date(a.executed_at))
    .slice(0, 4)

  const copyClientLink = () => {
    const url = `${window.location.origin}/client`
    navigator.clipboard?.writeText(url)
    toast.push('Client review link copied to clipboard', 'info')
  }

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle="Everything Dave has prepared, scheduled, and shipped — at a glance."
      >
        <div className="quick-actions">
          <Link to="/approvals" className="btn btn-primary">
            Review pending ({pending.length}) <IconArrowRight width={14} height={14} />
          </Link>
          <button className="btn btn-ghost" onClick={copyClientLink}>
            Copy client link
          </button>
        </div>
      </PageHeader>

      <div className="dave-strip rise">
        <span className="dave-dot" />
        <div className="strip-text">
          <strong>Dave is online.</strong> Last content run {relativeTime(system.dave.last_run)} ·
          next run {formatTime(system.dave.next_run)} · {system.dave.queue_depth} drafts in
          progress ·{' '}
          <span className="mono">
            publish mode: {system.publish_mode === 'dry_run' ? 'DRY-RUN (nothing posts live)' : 'LIVE'}
          </span>
        </div>
        <Link to="/system" className="btn btn-ghost btn-sm">
          System status
        </Link>
      </div>

      <div className="stat-grid">
        <StatCard
          label="Awaiting your approval"
          value={pending.length}
          hint={pending.length ? 'Dave is waiting on you' : 'All caught up'}
          color="var(--amber)"
          style={{ animationDelay: '0.05s' }}
        />
        <StatCard
          label="Scheduled"
          value={scheduled.length}
          hint={nextPost ? `Next: ${formatDateTime(nextPost.scheduled_for)}` : 'Nothing queued'}
          color="var(--blue-bright)"
          style={{ animationDelay: '0.1s' }}
        />
        <StatCard
          label="Posted (live)"
          value={postedLive.length}
          hint="Last 7 days"
          color="var(--green)"
          style={{ animationDelay: '0.15s' }}
        />
        <StatCard
          label="Failed / blocked"
          value={failedOrBlocked.length}
          hint={failedOrBlocked.length ? 'Needs attention' : 'No issues'}
          color="var(--red)"
          style={{ animationDelay: '0.2s' }}
        />
      </div>

      <div className="dash-columns">
        <div className="dash-stack">
          {/* Today from Dave */}
          <section className="panel rise" style={{ animationDelay: '0.15s' }}>
            <div className="panel-head">
              <h3>Today from Dave</h3>
              <Link to="/approvals" className="btn btn-ghost btn-sm">
                Open approvals
              </Link>
            </div>
            <div className="row-list">
              {todayFromDave.length === 0 && (
                <p className="faint" style={{ padding: '14px 16px' }}>
                  Dave hasn't produced anything new today yet.
                </p>
              )}
              {todayFromDave.map((a) => (
                <div
                  key={a.workflow_id}
                  className="row-item"
                  style={{ cursor: 'pointer' }}
                  onClick={() => navigate(`/approvals?open=${a.workflow_id}`)}
                >
                  <Thumb item={a} />
                  <div className="row-main">
                    <div className="row-title">{a.asset_name}</div>
                    <div className="row-sub">
                      {a.post_type} · {a.posting_window} · {a.workflow_id}
                    </div>
                  </div>
                  <div className="row-end">
                    <StatusBadge status={a.status} />
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Recent publish outcomes */}
          <section className="panel rise" style={{ animationDelay: '0.2s' }}>
            <div className="panel-head">
              <h3>Recent publish outcomes</h3>
              <Link to="/history" className="btn btn-ghost btn-sm">
                Full history
              </Link>
            </div>
            <div className="row-list">
              {recentOutcomes.map((e) => (
                <div key={e.id} className="row-item">
                  <span
                    className="integ-light"
                    style={{
                      background:
                        e.status === 'posted'
                          ? 'var(--green)'
                          : e.status === 'failed'
                            ? 'var(--red)'
                            : 'var(--orange)',
                      width: 9,
                      height: 9,
                    }}
                  />
                  <div className="row-main">
                    <div className="row-title">{e.asset_name}</div>
                    <div className="row-sub">
                      {e.platform} · <span className={`mode-chip ${e.publish_mode}`}>{e.publish_mode === 'dry_run' ? 'dry-run' : 'live'}</span>{' '}
                      · {relativeTime(e.executed_at)}
                    </div>
                  </div>
                  <div className="row-end">
                    <StatusBadge status={e.status} />
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>

        <div className="dash-stack">
          {/* Next scheduled post */}
          <section className="panel rise" style={{ animationDelay: '0.25s' }}>
            <div className="panel-head">
              <h3>Next scheduled post</h3>
            </div>
            {nextPost ? (
              <div style={{ padding: '14px 22px 20px' }}>
                <div className="row-item" style={{ padding: 0 }}>
                  <Thumb item={nextPost} size={56} />
                  <div className="row-main">
                    <div className="row-title">{nextPost.asset_name}</div>
                    <div className="row-sub">{nextPost.post_type} · Instagram</div>
                  </div>
                </div>
                <div
                  className="mono"
                  style={{ marginTop: 12, color: 'var(--blue-bright)', fontSize: 13 }}
                >
                  {formatDateTime(nextPost.scheduled_for)} ({relativeTime(nextPost.scheduled_for)})
                </div>
                <Link to="/queue" className="btn btn-ghost btn-sm" style={{ marginTop: 12 }}>
                  Open queue <IconArrowRight width={13} height={13} />
                </Link>
              </div>
            ) : (
              <p className="faint" style={{ padding: '14px 22px 20px' }}>
                Nothing scheduled yet.
              </p>
            )}
          </section>

          {/* System status mini */}
          <section className="panel rise" style={{ animationDelay: '0.3s' }}>
            <div className="panel-head">
              <h3>System status</h3>
              <Link to="/system" className="btn btn-ghost btn-sm">
                Details
              </Link>
            </div>
            <div style={{ padding: '8px 6px 10px' }}>
              {system.integrations.slice(0, 4).map((i) => (
                <div key={i.key} className="integration-row" style={{ padding: '9px 16px' }}>
                  <span className={`integ-light ${i.status}`} />
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div className="integ-name">{i.name}</div>
                  </div>
                  <span className="mono faint" style={{ fontSize: 10.5 }}>
                    {i.status}
                  </span>
                </div>
              ))}
            </div>
          </section>

          {/* Activity feed */}
          <section className="panel rise" style={{ animationDelay: '0.35s' }}>
            <div className="panel-head">
              <h3>Activity</h3>
            </div>
            <div className="row-list">
              {activity.map((a) => (
                <div key={a.id} className="row-item" style={{ padding: '8px 14px' }}>
                  <span
                    style={{
                      width: 8,
                      height: 8,
                      borderRadius: '50%',
                      flexShrink: 0,
                      background: ACTIVITY_COLORS[a.kind] ?? 'var(--text-faint)',
                    }}
                  />
                  <div className="row-main">
                    <div className="row-sub" style={{ color: 'var(--text-dim)', whiteSpace: 'normal' }}>
                      {a.text}
                    </div>
                  </div>
                  <span className="mono faint" style={{ fontSize: 10.5, flexShrink: 0 }}>
                    {relativeTime(a.at)}
                  </span>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </>
  )
}
