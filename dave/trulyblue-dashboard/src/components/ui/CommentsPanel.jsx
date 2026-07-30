import { useState } from 'react'
import { relativeTime } from '../../lib/format'

// Notes/comments thread on an approval item.
// `author` is who new comments post as ('You' in ops mode, 'Client' in review mode).
export default function CommentsPanel({ item, onAdd, author = 'You' }) {
  const [text, setText] = useState('')

  const submit = (e) => {
    e.preventDefault()
    const trimmed = text.trim()
    if (!trimmed) return
    onAdd(trimmed)
    setText('')
  }

  return (
    <div>
      <div className="field-label">Notes & comments</div>
      <div className="comments">
        {item.notes.length === 0 && (
          <p className="faint" style={{ fontSize: 13 }}>
            No notes yet.
          </p>
        )}
        {item.notes.map((n, i) => (
          <div key={i} className={`comment ${n.author === 'Dave' ? 'dave' : ''}`}>
            <div className="comment-meta">
              <span className="author">{n.author}</span>
              <span className="mono faint">{relativeTime(n.at)}</span>
            </div>
            {n.text}
          </div>
        ))}
        <form className="comment-form" onSubmit={submit}>
          <input
            className="input"
            placeholder="Add a note…"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button type="submit" className="btn btn-ghost btn-sm">
            Add
          </button>
        </form>
      </div>
    </div>
  )
}
