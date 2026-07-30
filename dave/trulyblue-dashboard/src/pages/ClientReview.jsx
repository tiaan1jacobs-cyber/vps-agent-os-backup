import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useContent } from '../store/ContentContext'
import { useToast } from '../store/ToastContext'
import MediaPreview from '../components/ui/MediaPreview'
import StatusBadge from '../components/ui/StatusBadge'
import { IconCheck, IconEdit, IconGlasses } from '../components/ui/Icons'

// Simplified, client-friendly review flow: one item at a time,
// plain language, no workflow/system terminology.
export default function ClientReview() {
  const { approvals, actions, loading } = useContent()
  const toast = useToast()
  const [changesOpen, setChangesOpen] = useState(false)
  const [note, setNote] = useState('')
  const [reviewedCount, setReviewedCount] = useState(0)

  const queue = useMemo(() => approvals.filter((a) => a.status === 'review'), [approvals])
  const total = reviewedCount + queue.length
  const current = queue[0]

  if (loading) return null

  const decide = (fn, message, tone) => {
    fn()
    setReviewedCount((c) => c + 1)
    setChangesOpen(false)
    setNote('')
    toast.push(message, tone)
  }

  return (
    <div className="client-shell">
      <div className="client-header rise">
        <div style={{ display: 'flex', alignItems: 'center', gap: 11 }}>
          <div className="brand-mark">
            <IconGlasses width={19} height={19} style={{ color: '#fff' }} />
          </div>
          <div>
            <div className="brand-name">
              Truly<span>Blue</span>
            </div>
            <div className="brand-sub">Content review</div>
          </div>
        </div>
        <Link to="/" className="btn btn-ghost btn-sm">
          Back to dashboard
        </Link>
      </div>

      {total > 0 && (
        <div className="client-progress rise">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
            <span className="dim">
              {current ? `Reviewing ${reviewedCount + 1} of ${total}` : 'Review complete'}
            </span>
            <span className="mono faint">
              {reviewedCount}/{total} done
            </span>
          </div>
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{ width: `${total ? (reviewedCount / total) * 100 : 0}%` }}
            />
          </div>
        </div>
      )}

      {!current ? (
        <div className="client-done rise">
          <div className="big-check">
            <IconCheck width={30} height={30} />
          </div>
          <h2>All reviewed — thank you!</h2>
          <p className="dim">
            Everything you approved is being scheduled. Anything you asked to change goes back to
            the content team and will reappear here once it's updated.
          </p>
        </div>
      ) : (
        <article className="panel client-card approval-card rise" key={current.workflow_id}>
          <MediaPreview item={current}>
            <StatusBadge status={current.status} clientMode />
          </MediaPreview>

          <div className="approval-body" style={{ gap: 14, padding: '20px 24px 24px' }}>
            <div>
              <h2 style={{ fontSize: 20 }}>{current.asset_name}</h2>
              <p className="dim" style={{ fontSize: 13, marginTop: 3 }}>
                {current.post_type === 'reel'
                  ? 'Short video'
                  : current.post_type === 'carousel'
                    ? 'Multi-photo post'
                    : current.post_type === 'story'
                      ? '24-hour story'
                      : 'Photo post'}{' '}
                for Instagram · recommended for {current.recommended_time_local || current.posting_window}
              </p>
            </div>

            <div>
              <div className="field-label">Opening line</div>
              <p className="hook-text">{current.hook}</p>
            </div>

            <div>
              <div className="field-label">Caption</div>
              <p style={{ fontSize: 14, color: 'var(--text-dim)' }}>{current.caption}</p>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              <span className="cta-chip">
                {current.cta} <span className="arrow">→</span>
              </span>
            </div>

            <div className="tags">
              {current.hashtags.map((h) => (
                <span key={h} className="tag">
                  {h}
                </span>
              ))}
            </div>

            {changesOpen ? (
              <form
                className="changes-form"
                onSubmit={(e) => {
                  e.preventDefault()
                  decide(
                    () => actions.requestChanges(current.workflow_id, note.trim() || undefined),
                    'Thanks — your feedback was sent to the content team.',
                    'warn'
                  )
                }}
              >
                <textarea
                  className="textarea"
                  autoFocus
                  placeholder="Tell us what you'd like changed…"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                />
                <div className="changes-form-actions">
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setChangesOpen(false)}
                  >
                    Cancel
                  </button>
                  <button type="submit" className="btn btn-changes">
                    Send feedback
                  </button>
                </div>
              </form>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: 10 }}>
                <button className="btn btn-changes" onClick={() => setChangesOpen(true)}>
                  <IconEdit width={14} height={14} /> Request changes
                </button>
                <button
                  className="btn btn-approve"
                  onClick={() =>
                    decide(
                      () => actions.approve(current.workflow_id, current.scheduled_for || current.recommended_scheduled_for),
                      `Approved — ${current.asset_name}`,
                      'success'
                    )
                  }
                >
                  <IconCheck width={15} height={15} /> Looks great — approve
                </button>
              </div>
            )}

            <p className="faint" style={{ fontSize: 12, textAlign: 'center' }}>
              Nothing is posted until your team gives final scheduling approval.
            </p>
          </div>
        </article>
      )}
    </div>
  )
}
