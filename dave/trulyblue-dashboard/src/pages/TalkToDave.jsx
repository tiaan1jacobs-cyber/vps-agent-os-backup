import { useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../components/layout/PageHeader'
import { talkToDave } from '../api/client'

const starterQuestions = [
  'What will run if I click Run Dave now?',
  'Where did this content come from?',
  'Is Dave ready to post live?',
]

export default function TalkToDave() {
  const [messages, setMessages] = useState([
    {
      role: 'Dave',
      text: 'Hi Tiaan. Ask me what will run, what prompt/rules I use, where content came from, or what is blocking live posting.',
    },
  ])
  const [input, setInput] = useState('')
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(false)

  const send = async (text = input) => {
    const message = text.trim()
    if (!message || loading) return
    setInput('')
    setMessages((items) => [...items, { role: 'You', text: message }])
    setLoading(true)
    try {
      const response = await talkToDave(message)
      setSummary(response.system_summary)
      setMessages((items) => [
        ...items,
        {
          role: response.speaker || 'Dave',
          text: response.reply,
          actions: response.suggested_actions || [],
        },
      ])
    } catch (err) {
      setMessages((items) => [
        ...items,
        { role: 'Dave', text: `I could not answer because the backend returned: ${err.message}` },
      ])
    } finally {
      setLoading(false)
    }
  }

  const onSubmit = (event) => {
    event.preventDefault()
    send()
  }

  return (
    <>
      <PageHeader
        title="Talk to Dave"
        subtitle="Ask Dave what will run, what prompt/rules are being used, and what is blocking posting."
      >
        <Link to="/agents" className="btn btn-primary">
          Run / inspect workers
        </Link>
      </PageHeader>

      <section className="panel rise dave-chat-shell">
        <div className="dave-chat-main">
          <div className="dave-chat-log">
            {messages.map((item, index) => (
              <div key={`${item.role}-${index}`} className={`dave-message ${item.role === 'You' ? 'you' : 'dave'}`}>
                <div className="dave-message-role">{item.role}</div>
                <div className="dave-message-text">{item.text}</div>
                {item.actions?.length > 0 && (
                  <div className="dave-message-actions">
                    {item.actions.map((action) => (
                      <Link key={action.href} to={action.href} className="btn btn-ghost btn-sm">
                        {action.label}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {loading && <div className="dave-typing">Dave is checking the system…</div>}
          </div>

          <form className="dave-chat-form" onSubmit={onSubmit}>
            <textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask Dave: what will run, what prompt is used, where did the asset come from…"
              rows={3}
            />
            <button className="btn btn-primary" disabled={loading || !input.trim()}>
              Ask Dave
            </button>
          </form>
        </div>

        <aside className="dave-chat-side">
          <div className="agent-label">Starter questions</div>
          <div className="dave-starters">
            {starterQuestions.map((question) => (
              <button key={question} className="btn btn-ghost" onClick={() => send(question)} disabled={loading}>
                {question}
              </button>
            ))}
          </div>

          <div className="agent-label">Live system readout</div>
          <div className="dave-chat-readout">
            <div><span>Publish mode</span><strong>{summary?.publish_mode || 'dry_run'}</strong></div>
            <div><span>Agents visible</span><strong>{summary?.agent_count ?? '—'}</strong></div>
            <div><span>Review cards</span><strong>{summary?.approval_counts?.needs_approval ?? '—'}</strong></div>
          </div>
        </aside>
      </section>
    </>
  )
}
