import { useState } from 'react'
import StatusBadge from './ui/StatusBadge'
import InstagramPostPreview from './InstagramPostPreview'
import ScheduleField from './ui/ScheduleField'
import { IconCheck, IconX, IconEdit } from './ui/Icons'
import { relativeTime } from '../lib/format'
import { generationModeLabel } from '../lib/status'

const FEEDBACK_TAGS = [
  ['good_hook', 'Good hook'], ['use_more_like_this', 'Use more like this'],
  ['caption_too_generic', 'Caption too generic'], ['hook_too_weak', 'Hook too weak'],
  ['cta_too_weak', 'CTA too weak'], ['needs_problem_solution', 'Needs problem → solution'],
  ['needs_before_after', 'Needs before → after'], ['image_too_flat', 'Image too flat'],
  ['needs_lifestyle_image', 'Needs lifestyle image'], ['too_many_similar_products', 'Too many similar products'],
  ['do_not_use_asset', 'Do not use this asset again'],
]

// The core review unit. Shows preview + copy, and (when actionable)
// approve / reject / request-changes plus a schedule picker.
export default function ApprovalCard({ item, actions, toast, onOpen, style }) {
  const [captionOpen, setCaptionOpen] = useState(false)
  const [schedule, setSchedule] = useState(item.scheduled_for || item.recommended_scheduled_for)
  const [changesOpen, setChangesOpen] = useState(false)
  const [feedbackMode, setFeedbackMode] = useState('draft')
  const [changesNote, setChangesNote] = useState('')
  const [selectedTags, setSelectedTags] = useState([])
  const [saving, setSaving] = useState(false)

  const actionable = item.status === 'review'
  const lastNote = item.notes[item.notes.length - 1]

  const approve = async () => {
    setSaving(true)
    try {
      await actions.approve(item.workflow_id, schedule)
      toast.push(schedule ? `Approved & scheduled — ${item.asset_name}` : `Approved — ${item.asset_name}`, 'success')
    } catch (error) {
      toast.push(`Dave could not save this approval: ${error.message}`, 'danger')
    } finally {
      setSaving(false)
    }
  }

  const openFeedback = (mode) => {
    setFeedbackMode(mode)
    setChangesOpen(true)
  }

  const sendFeedback = async (e) => {
    e.preventDefault()
    setSaving(true)
    const note = changesNote.trim() || undefined
    try {
      if (feedbackMode === 'rejected') {
        await actions.reject(item.workflow_id, note, selectedTags)
        toast.push(`Rejected with learning feedback — ${item.asset_name}`, 'danger')
      } else {
        await actions.requestChanges(item.workflow_id, note, selectedTags)
        toast.push(`Sent back to Dave with learning feedback — ${item.asset_name}`, 'warn')
      }
      setChangesOpen(false)
      setChangesNote('')
      setSelectedTags([])
    } catch (error) {
      toast.push(`Dave could not save your feedback: ${error.message}`, 'danger')
    } finally {
      setSaving(false)
    }
  }

  const toggleTag = (tag) => {
    setSelectedTags((current) => current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag])
  }

  return (
    <article className="approval-card rise" style={style}>
      <div className="approval-instagram-preview">
        <div className="approval-preview-status">
          <StatusBadge status={item.status} />
        </div>
        <InstagramPostPreview item={item} />
      </div>

      <div className="approval-body">
        <div className="approval-title-row">
          <div style={{ minWidth: 0 }}>
            <button
              className="asset-name"
              style={{ textAlign: 'left', padding: 0 }}
              onClick={() => onOpen?.(item)}
              title="Open details"
            >
              {item.asset_name}
            </button>
            <div className="asset-meta">
              <span>{item.workflow_id}</span>
              <span className="sep">·</span>
              <span>{generationModeLabel(item.generation_mode)}</span>
              <span className="sep">·</span>
              <span>{relativeTime(item.created_at)}</span>
            </div>
          </div>
        </div>

        <div>
          <div className="field-label">Hook</div>
          <p className="hook-text">{item.hook}</p>
        </div>

        <div>
          <div className="field-label">Caption</div>
          <p className={`caption-text ${captionOpen ? 'open' : ''}`}>{item.caption}</p>
          {item.caption.length > 140 && (
            <button className="caption-toggle" onClick={() => setCaptionOpen((v) => !v)}>
              {captionOpen ? 'Show less' : 'Read full caption'}
            </button>
          )}
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
          <span className="cta-chip">
            {item.cta} <span className="arrow">→</span>
          </span>
        </div>

        <div className="tags">
          {item.hashtags.map((h) => (
            <span key={h} className="tag">
              {h}
            </span>
          ))}
        </div>

        <div className="reason-box">
          <div>
            <span className="who">Why Dave picked this</span>
            {item.reason}
          </div>
        </div>

        {item.learning_summary?.visible_notes?.length > 0 && (
          <div className="reason-box learning-box">
            <div>
              <span className="who">Dave learning used</span>
              <ul>{item.learning_summary.visible_notes.slice(0, 5).map((note) => <li key={note}>{note}</li>)}</ul>
            </div>
          </div>
        )}

        {item.source_asset_status === 'missing_exact_local_asset' && (
          <div className="source-warning">
            Exact source image missing locally. Dave is showing a placeholder instead of reusing a similar file.
          </div>
        )}

        {item.media_edit_applied_steps?.length > 0 && (
          <details className="edit-steps">
            <summary>Media edited ({item.media_edit_applied_steps.length} steps)</summary>
            <ul>
              {item.media_edit_applied_steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ul>
          </details>
        )}

        {lastNote && !actionable && (
          <div className="note-box">
            <strong>{lastNote.author === 'Dave' ? 'Note from Dave' : 'Your note'}</strong>
            {lastNote.text}
          </div>
        )}

        {actionable && (
          <>
            <ScheduleField
              value={schedule}
              onChange={setSchedule}
              label={`Schedule · Dave recommends ${item.recommended_time_local || item.posting_window}`}
            />

            {changesOpen ? (
              <form className="changes-form" onSubmit={sendFeedback}>
                <div className="field-label">Tell Dave what to learn</div>
                <div className="feedback-tags">
                  {FEEDBACK_TAGS.map(([tag, label]) => (
                    <button type="button" key={tag} className={`feedback-tag ${selectedTags.includes(tag) ? 'selected' : ''}`} onClick={() => toggleTag(tag)}>
                      {label}
                    </button>
                  ))}
                </div>
                <textarea
                  className="textarea"
                  autoFocus
                  placeholder="Add anything else Dave should change as new information arrives…"
                  value={changesNote}
                  onChange={(e) => setChangesNote(e.target.value)}
                />
                <div className="changes-form-actions">
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setChangesOpen(false)}>
                    Cancel
                  </button>
                  <button disabled={saving} type="submit" className={`btn btn-sm ${feedbackMode === 'rejected' ? 'btn-reject' : 'btn-changes'}`}>
                    {feedbackMode === 'rejected' ? 'Reject and teach Dave' : 'Send changes to Dave'}
                  </button>
                </div>
              </form>
            ) : (
              <div className="approval-actions">
                <button className="btn btn-reject" onClick={() => openFeedback('rejected')}>
                  <IconX width={14} height={14} /> Reject
                </button>
                <button className="btn btn-changes" onClick={() => openFeedback('draft')}>
                  <IconEdit width={14} height={14} /> Changes
                </button>
                <button disabled={saving} className="btn btn-approve" onClick={approve}>
                  <IconCheck width={14} height={14} /> {schedule ? 'Approve & schedule' : 'Approve'}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </article>
  )
}
