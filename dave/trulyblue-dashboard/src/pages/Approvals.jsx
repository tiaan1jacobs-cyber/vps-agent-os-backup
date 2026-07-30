import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useContent } from '../store/ContentContext'
import { useToast } from '../store/ToastContext'
import PageHeader from '../components/layout/PageHeader'
import FilterBar from '../components/ui/FilterBar'
import ApprovalCard from '../components/ApprovalCard'
import ApprovalDrawer from '../components/ApprovalDrawer'
import EmptyState from '../components/ui/EmptyState'
import { POST_TYPES, POSTING_WINDOWS } from '../lib/status'

const SEGMENTS = [
  { value: 'review', label: 'Needs review' },
  { value: 'draft', label: 'Drafts' },
  { value: 'approved', label: 'Approved' },
  { value: 'scheduled', label: 'Scheduled' },
  { value: 'all', label: 'All' },
]

export default function Approvals() {
  const { approvals, currentApprovals, actions, loading } = useContent()
  const toast = useToast()
  const [params, setParams] = useSearchParams()

  const [search, setSearch] = useState('')
  const [segment, setSegment] = useState('review')
  const [type, setType] = useState('all')
  const [windowFilter, setWindowFilter] = useState('all')
  const [scope, setScope] = useState('current')

  const scopedApprovals = scope === 'current' ? currentApprovals : approvals

  const openId = params.get('open')
  const openItem = approvals.find((a) => a.workflow_id === openId)

  const counts = useMemo(() => {
    const c = { all: scopedApprovals.length }
    for (const s of ['review', 'draft', 'approved', 'scheduled']) {
      c[s] = scopedApprovals.filter((a) => a.status === s).length
    }
    return c
  }, [scopedApprovals])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return scopedApprovals.filter((a) => {
      if (segment !== 'all' && a.status !== segment) return false
      if (type !== 'all' && a.post_type !== type) return false
      if (windowFilter !== 'all' && a.posting_window !== windowFilter) return false
      if (
        q &&
        ![a.asset_name, a.hook, a.caption, a.workflow_id, a.cover_text]
          .join(' ')
          .toLowerCase()
          .includes(q)
      )
        return false
      return true
    })
  }, [scopedApprovals, segment, type, windowFilter, search])

  if (loading) return null

  return (
    <>
      <PageHeader
        title="Approvals"
        subtitle="Review the current batch. Nothing goes live without your sign-off."
      />

      <div className="current-batch-banner">
        <div>
          <strong>Current batch</strong>
          <span>{currentApprovals.length} newest posts are ready for a clean review.</span>
        </div>
        <span>Older records are safely kept in history.</span>
      </div>

      <FilterBar
        search={search}
        onSearch={setSearch}
        segments={SEGMENTS.map((s) => ({ ...s, count: counts[s.value] }))}
        segmentValue={segment}
        onSegment={setSegment}
      >
        <select className="select" value={scope} onChange={(e) => setScope(e.target.value)}>
          <option value="current">Current batch ({currentApprovals.length})</option>
          <option value="history">All history ({approvals.length})</option>
        </select>
        <select className="select" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="all">All types</option>
          {POST_TYPES.map((t) => (
            <option key={t} value={t}>
              {t[0].toUpperCase() + t.slice(1)}
            </option>
          ))}
        </select>
        <select
          className="select"
          value={windowFilter}
          onChange={(e) => setWindowFilter(e.target.value)}
        >
          <option value="all">All windows</option>
          {POSTING_WINDOWS.map((w) => (
            <option key={w} value={w}>
              {w}
            </option>
          ))}
        </select>
      </FilterBar>

      {filtered.length === 0 ? (
        <div className="panel">
          <EmptyState
            icon="🕶️"
            title="Nothing here"
            text={
              segment === 'review'
                ? 'No content waiting on you — Dave will queue new items on his next run.'
                : 'No items match the current filters.'
            }
          />
        </div>
      ) : (
        <div className="approval-grid">
          {filtered.map((item, i) => (
            <ApprovalCard
              key={item.workflow_id}
              item={item}
              actions={actions}
              toast={toast}
              onOpen={(it) => setParams({ open: it.workflow_id })}
              style={{ animationDelay: `${Math.min(i * 0.06, 0.4)}s` }}
            />
          ))}
        </div>
      )}

      {openItem && (
        <ApprovalDrawer
          item={openItem}
          actions={actions}
          toast={toast}
          onClose={() => setParams({})}
        />
      )}
    </>
  )
}
