import { useState } from 'react'
import Drawer from './ui/Drawer'
import MediaPreview from './ui/MediaPreview'
import StatusBadge from './ui/StatusBadge'
import ScheduleField from './ui/ScheduleField'
import CommentsPanel from './ui/CommentsPanel'
import { IconCheck, IconX, IconEdit } from './ui/Icons'
import { formatDateTime } from '../lib/format'
import { generationModeLabel } from '../lib/status'

const FEEDBACK_TAGS = [
  ['good_hook', 'Good hook'],
  ['use_more_like_this', 'Use more like this'],
  ['caption_too_generic', 'Caption too generic'],
  ['hook_too_weak', 'Hook too weak'],
  ['cta_too_weak', 'CTA too weak'],
  ['needs_problem_solution', 'Needs problem → solution'],
  ['needs_before_after', 'Needs before → after'],
  ['image_too_flat', 'Image too flat'],
  ['needs_lifestyle_image', 'Needs lifestyle image'],
  ['too_many_similar_products', 'Too many similar products'],
  ['do_not_use_asset', 'Do not use this asset again'],
]

// Full detail view for one approval item. Read-only spec on top,
// editable controls (schedule, notes, decisions) below.
export default function ApprovalDrawer({ item, actions, toast, onClose }) {
  const [schedule, setSchedule] = useState(item.scheduled_for || item.recommended_scheduled_for)
  const [changesOpen, setChangesOpen] = useState(false)
  const [feedbackMode, setFeedbackMode] = useState('draft')
  const [changesNote, setChangesNote] = useState('')
  const [selectedTags, setSelectedTags] = useState([])
  const [saving, setSaving] = useState(false)
  const [captionEditing, setCaptionEditing] = useState(false)
  const [captionDraft, setCaptionDraft] = useState(item.caption || '')

  const actionable = item.status === 'review'
  const scheduled = item.status === 'scheduled' || item.status === 'approved'

  const approve = async () => {
    setSaving(true)
    try {
      await actions.approve(item.workflow_id, schedule)
      toast.push(schedule ? `Approved & scheduled — ${item.asset_name}` : `Approved — ${item.asset_name}`, 'success')
      onClose()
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
      onClose()
    } catch (error) {
      toast.push(`Dave could not save your feedback: ${error.message}`, 'danger')
    } finally {
      setSaving(false)
    }
  }

  const toggleTag = (tag) => {
    setSelectedTags((current) => current.includes(tag) ? current.filter((item) => item !== tag) : [...current, tag])
  }

  const saveCaption = async () => {
    const caption = captionDraft.trim()
    if (!caption) {
      toast.push('Caption cannot be empty', 'danger')
      return
    }
    setSaving(true)
    try {
      await actions.editCaption(item.workflow_id, caption)
      setCaptionEditing(false)
      toast.push('Caption saved to this exact card', 'success')
    } catch (error) {
      toast.push(`Dave could not save the caption: ${error.message}`, 'danger')
    } finally {
      setSaving(false)
    }
  }

  const spec = [
    ['Workflow ID', item.workflow_id, true],
    ['Status', null],
    ['Post type', item.post_type],
    ['Posting window', item.posting_window],
    ['Generation mode', generationModeLabel(item.generation_mode)],
    ['Created', formatDateTime(item.created_at), true],
    ['Last updated', formatDateTime(item.updated_at), true],
    ['Scheduled for', item.scheduled_for ? formatDateTime(item.scheduled_for) : 'Not scheduled', true],
  ]

  return (
    <Drawer title={item.asset_name} onClose={onClose}>
      <MediaPreview item={item}>
        <StatusBadge status={item.status} />
      </MediaPreview>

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
            <ul>
              {item.learning_summary.visible_notes.map((note) => <li key={note}>{note}</li>)}
            </ul>
          </div>
        </div>
      )}

      {item.source_asset_status === 'missing_exact_local_asset' && (
        <div className="source-warning">
          Exact source image missing locally. Dave used a placeholder instead of a similar-looking file.
          {item.source_asset_note ? ` ${item.source_asset_note}` : ''}
        </div>
      )}

      {item.media_edit_applied_steps?.length > 0 && (
        <div className="reason-box">
          <div>
            <span className="who">Media editor applied</span>
            <ul>
              {item.media_edit_applied_steps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ul>
            {item.media_edit_report_path && (
              <code className="mono">{item.media_edit_report_path}</code>
            )}
          </div>
        </div>
      )}

      <div className="spec-grid">
        {spec.map(([label, value, mono]) => (
          <div key={label} className="spec-cell">
            <div className="field-label">{label}</div>
            {label === 'Status' ? (
              <StatusBadge status={item.status} />
            ) : (
              <div className={`value ${mono ? 'mono' : ''}`}>{value}</div>
            )}
          </div>
        ))}
      </div>

      <div>
        <div className="field-label">Hook</div>
        <p className="hook-text">{item.hook}</p>
      </div>

      <div>
        <div className="field-label">Caption</div>
        {captionEditing ? (
          <>
            <textarea
              className="textarea"
              value={captionDraft}
              onChange={(e) => setCaptionDraft(e.target.value)}
              aria-label="Edit caption"
            />
            <div className="changes-form-actions">
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setCaptionDraft(item.caption || ''); setCaptionEditing(false) }}>
                Cancel
              </button>
              <button type="button" disabled={saving} className="btn btn-sm btn-approve" onClick={saveCaption}>
                Save caption
              </button>
            </div>
          </>
        ) : (
          <>
            <p style={{ fontSize: 13.5, color: 'var(--text-dim)' }}>{item.caption}</p>
            {actionable && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setCaptionEditing(true)}>
                Edit caption
              </button>
            )}
          </>
        )}
      </div>

      <div>
        <div className="field-label">Call to action</div>
        <span className="cta-chip">
          {item.cta} <span className="arrow">→</span>
        </span>
      </div>

      <div>
        <div className="field-label">Cover text</div>
        <p className="hook-text" style={{ fontFamily: 'var(--font-display)' }}>{item.cover_text}</p>
      </div>

      <div>
        <div className="field-label">Hashtags</div>
        <div className="tags">
          {item.hashtags.map((h) => (
            <span key={h} className="tag">
              {h}
            </span>
          ))}
        </div>
      </div>

      {(actionable || scheduled) && (
        <ScheduleField
          value={schedule}
          onChange={(v) => {
            setSchedule(v)
            if (scheduled) {
              actions.setSchedule(item.workflow_id, v)
              toast.push(v ? 'Schedule updated' : 'Unscheduled — back to approved', 'info')
            }
          }}
          label={`Schedule · Dave recommends ${item.recommended_time_local || item.posting_window}`}
        />
      )}

      {actionable &&
        (changesOpen ? (
          <form className="changes-form" onSubmit={sendFeedback}>
            <div className="field-label">Tell Dave what to learn</div>
            <div className="feedback-tags">
              {FEEDBACK_TAGS.map(([tag, label]) => (
                <button
                  type="button"
                  key={tag}
                  className={`feedback-tag ${selectedTags.includes(tag) ? 'selected' : ''}`}
                  onClick={() => toggleTag(tag)}
                >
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
        ))}

      <CommentsPanel item={item} onAdd={(text) => actions.addNote(item.workflow_id, 'You', text)} />
    </Drawer>
  )
}
