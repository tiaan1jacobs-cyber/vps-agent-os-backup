import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useContent } from '../store/ContentContext'
import PageHeader from '../components/layout/PageHeader'
import StatusBadge from '../components/ui/StatusBadge'
import EmptyState from '../components/ui/EmptyState'
import { formatDateTime, relativeTime } from '../lib/format'

const SEGMENTS = [
  { value: 'all', label: 'All' },
  { value: 'posted', label: 'Posted' },
  { value: 'failed', label: 'Failed' },
  { value: 'blocked', label: 'Blocked' },
]

// Execution log: every publish attempt (dry-run and live) with a detail panel.
export default function History() {
  const { executions, system, loading } = useContent()
  const [segment, setSegment] = useState('all')
  const [mode, setMode] = useState('all')
  const [selectedId, setSelectedId] = useState(null)

  const sorted = useMemo(
    () => [...executions].sort((a, b) => new Date(b.executed_at) - new Date(a.executed_at)),
    [executions]
  )

  const filtered = sorted.filter(
    (e) =>
      (segment === 'all' || e.status === segment) &&
      (mode === 'all' || e.publish_mode === mode)
  )

  const selected = executions.find((e) => e.id === selectedId) ?? filtered[0]
  const blockers = executions.filter((e) => e.external_blocker)

  if (loading) return null

  return (
    <>
      <PageHeader
        title="Publish History"
        subtitle="Every publish attempt Dave has executed — dry-run rehearsals and live posts."
      >
        <span
          className={`mode-chip ${system.publish_mode}`}
          title="Current global publish mode"
          style={{ fontSize: 11, padding: '6px 12px' }}
        >
          system mode: {system.publish_mode === 'dry_run' ? 'dry-run' : 'live'}
        </span>
      </PageHeader>

      {/* External blockers panel */}
      {blockers.length > 0 && (
        <div className="blocker-box rise" style={{ marginBottom: 20 }}>
          <strong>External blocker{blockers.length > 1 ? 's' : ''} active</strong>
          {blockers.map((b) => (
            <div key={b.id} style={{ marginTop: 4 }}>
              {b.external_blocker}{' '}
              <Link to="/system" style={{ color: 'var(--orange)', textDecoration: 'underline' }}>
                Fix in Integrations →
              </Link>
            </div>
          ))}
        </div>
      )}

      <div className="filter-bar rise">
        <div className="segments">
          {SEGMENTS.map((s) => (
            <button
              key={s.value}
              className={segment === s.value ? 'on' : ''}
              onClick={() => setSegment(s.value)}
            >
              {s.label}
            </button>
          ))}
        </div>
        <select className="select" value={mode} onChange={(e) => setMode(e.target.value)}>
          <option value="all">All modes</option>
          <option value="live">Live only</option>
          <option value="dry_run">Dry-run only</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="panel rise">
          <EmptyState
            icon="📭"
            title="No executions match"
            text="Adjust the filters, or wait for the next scheduled publish."
          />
        </div>
      ) : (
        <div className="history-layout">
          <div className="panel rise" style={{ overflow: 'auto' }}>
            <table className="history-table">
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Platform</th>
                  <th>Mode</th>
                  <th>Status</th>
                  <th>Executed</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((e) => (
                  <tr
                    key={e.id}
                    className={`clickable-row ${selected?.id === e.id ? 'selected' : ''}`}
                    onClick={() => setSelectedId(e.id)}
                  >
                    <td>
                      <div style={{ fontWeight: 600 }}>{e.asset_name}</div>
                      <div className="mono faint" style={{ fontSize: 11 }}>
                        {e.workflow_id}
                      </div>
                    </td>
                    <td>{e.platform}</td>
                    <td>
                      <span className={`mode-chip ${e.publish_mode}`}>
                        {e.publish_mode === 'dry_run' ? 'dry-run' : 'live'}
                      </span>
                    </td>
                    <td>
                      <StatusBadge status={e.status} />
                    </td>
                    <td>
                      <span className="mono" style={{ fontSize: 12 }}>
                        {formatDateTime(e.executed_at)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Detail panel */}
          {selected && (
            <aside className="panel exec-detail rise" style={{ animationDelay: '0.1s' }}>
              <div>
                <div className="field-label">Execution detail</div>
                <h3>{selected.asset_name}</h3>
              </div>
              <StatusBadge status={selected.status} />

              <div className="spec-grid" style={{ gridTemplateColumns: '1fr' }}>
                <div className="spec-cell">
                  <div className="field-label">Workflow ID</div>
                  <div className="value mono">{selected.workflow_id}</div>
                </div>
                <div className="spec-cell">
                  <div className="field-label">Platform / Mode</div>
                  <div className="value">
                    {selected.platform} ·{' '}
                    <span className={`mode-chip ${selected.publish_mode}`}>
                      {selected.publish_mode === 'dry_run' ? 'dry-run' : 'live'}
                    </span>
                  </div>
                </div>
                <div className="spec-cell">
                  <div className="field-label">Scheduled for</div>
                  <div className="value mono">{formatDateTime(selected.scheduled_for)}</div>
                </div>
                <div className="spec-cell">
                  <div className="field-label">Executed at</div>
                  <div className="value mono">
                    {formatDateTime(selected.executed_at)} ({relativeTime(selected.executed_at)})
                  </div>
                </div>
                <div className="spec-cell">
                  <div className="field-label">Remote post ID</div>
                  <div className="value mono">{selected.remote_post_id ?? '— none —'}</div>
                </div>
              </div>

              {selected.error && (
                <div className="error-box">
                  <strong>Error</strong>
                  {selected.error}
                </div>
              )}

              {selected.external_blocker && (
                <div className="blocker-box">
                  <strong>External blocker</strong>
                  {selected.external_blocker}
                </div>
              )}
            </aside>
          )}
        </div>
      )}
    </>
  )
}
