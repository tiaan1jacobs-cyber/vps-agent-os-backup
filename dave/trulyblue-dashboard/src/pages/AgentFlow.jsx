import { useEffect, useState } from 'react'
import PageHeader from '../components/layout/PageHeader'
import { fetchAgentFlow, fetchControlRoom, runDraftCycle, savePromptDraft, activatePrompt } from '../api/client'
import { IconArrowRight, IconLayers } from '../components/ui/Icons'

const statusClass = (status) => {
  if (['complete', 'complete_ai', 'passed'].includes(status)) return 'good'
  if (['missing', 'blocked', 'failed'].includes(status)) return 'warn'
  if (['running'].includes(status)) return 'active'
  return 'neutral'
}

export default function AgentFlow() {
  const [flow, setFlow] = useState(null)
  const [activeKey, setActiveKey] = useState(null)
  const [runState, setRunState] = useState({ status: 'idle', message: '' })
  const [controlRoom, setControlRoom] = useState(null)
  const [controlState, setControlState] = useState({ worker: '', text: '', status: 'idle', message: '' })

  useEffect(() => {
    let alive = true
    fetchAgentFlow().then((payload) => {
      if (!alive) return
      setFlow(payload)
      setActiveKey(payload.agents?.[0]?.key ?? null)
    })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    let alive = true
    fetchControlRoom().then((payload) => {
      if (!alive) return
      setControlRoom(payload)
      const worker = payload.workers?.[0]
      const active = worker?.versions?.find((version) => version.version === worker.active_version) || worker?.versions?.[0]
      setControlState({ worker: worker?.key || '', text: active?.text || '', status: 'idle', message: '' })
    }).catch((error) => {
      if (alive) setControlState((current) => ({ ...current, status: 'failed', message: error.message }))
    })
    return () => { alive = false }
  }, [])

  if (!flow) return null

  const active = flow.agents.find((agent) => agent.key === activeKey) || flow.agents[0]

  const refreshFlow = async () => {
    const payload = await fetchAgentFlow()
    setFlow(payload)
    setActiveKey((current) => current ?? payload.agents?.[0]?.key ?? null)
  }

  const savePrompt = async () => {
    setControlState((current) => ({ ...current, status: 'saving', message: 'Saving a versioned draft…' }))
    try {
      const saved = await savePromptDraft(controlState.worker, controlState.text)
      setControlRoom((current) => ({
        ...current,
        workers: current.workers.map((worker) => worker.key === controlState.worker ? { ...worker, versions: [...worker.versions, saved] } : worker),
      }))
      setControlState((current) => ({ ...current, status: 'saved', message: `${saved.version} saved as a draft. Activate it only after reviewing the change.` }))
    } catch (error) {
      setControlState((current) => ({ ...current, status: 'failed', message: error.message }))
    }
  }

  const activateSelectedPrompt = async (version) => {
    setControlState((current) => ({ ...current, status: 'saving', message: `Activating ${version}…` }))
    try {
      const active = await activatePrompt(controlState.worker, version)
      setControlRoom((current) => ({
        ...current,
        workers: current.workers.map((worker) => worker.key === controlState.worker ? { ...worker, active_version: active.version, versions: worker.versions.map((item) => ({ ...item, status: item.version === active.version ? 'active' : item.status })) } : worker),
      }))
      setControlState((current) => ({ ...current, status: 'saved', message: `${active.version} is now active for ${controlState.worker}.` }))
    } catch (error) {
      setControlState((current) => ({ ...current, status: 'failed', message: error.message }))
    }
  }

  const selectPromptWorker = (workerKey) => {
    const worker = controlRoom?.workers?.find((item) => item.key === workerKey)
    const active = worker?.versions?.find((version) => version.version === worker.active_version) || worker?.versions?.[0]
    setControlState({ worker: workerKey, text: active?.text || '', status: 'idle', message: '' })
  }

  const selectedPromptWorker = controlRoom?.workers?.find((worker) => worker.key === controlState.worker)

  const runNow = async () => {
    setRunState({ status: 'running', message: 'Dave is running the safe draft pipeline…' })
    try {
      const result = await runDraftCycle(5)
      await refreshFlow()
      setRunState({
        status: 'complete',
        message: `${result.message} Created ${result.approval_count} approval cards: ${result.chosen_assets.join(', ')}`,
      })
    } catch (err) {
      setRunState({ status: 'failed', message: err.message })
    }
  }

  return (
    <>
      <PageHeader
        title="Dave Agent Flow"
        subtitle="See every worker, what it reads, what it writes, and what the next worker uses."
      />

      <section className="panel agent-hero rise">
        <div>
          <div className="agent-kicker">Visual OS model</div>
          <h2>{flow.headline}</h2>
          <p>{flow.simple_model}</p>
          <p>{flow.background_model?.simple_explanation}</p>
        </div>
        <div className="agent-background-box">
          <strong>Background automation</strong>
          <span>{flow.background_model?.scheduler_missing}</span>
          <button className="btn btn-approve" onClick={runNow} disabled={runState.status === 'running'}>
            {runState.status === 'running' ? 'Running Dave…' : 'Run Dave now'}
          </button>
          {runState.message && <span className={`agent-run-message ${runState.status}`}>{runState.message}</span>}
        </div>
      </section>

      <section className="agent-flow-strip rise" style={{ animationDelay: '0.05s' }}>
        {flow.agents.map((agent, index) => (
          <button
            key={agent.key}
            className={`agent-node ${agent.key === active?.key ? 'active' : ''}`}
            onClick={() => setActiveKey(agent.key)}
          >
            <span className={`agent-dot ${statusClass(agent.status)}`} />
            <span>{index + 1}. {agent.name.replace(' agent', '')}</span>
          </button>
        ))}
      </section>

      {active && (
        <div className="agent-detail-grid">
          <section className="panel agent-detail rise" style={{ animationDelay: '0.1s' }}>
            <div className="agent-detail-head">
              <div className="agent-icon"><IconLayers width={20} height={20} /></div>
              <div>
                <h3>{active.name}</h3>
                <p>{active.plain_job}</p>
              </div>
              <span className={`agent-status ${statusClass(active.status)}`}>{active.status}</span>
            </div>

            <div className="agent-io-row">
              <div>
                <div className="agent-label">Input used as prompt/context</div>
                <code>{active.input_path}</code>
              </div>
              <IconArrowRight width={18} height={18} />
              <div>
                <div className="agent-label">Output created</div>
                <code>{active.output_path}</code>
              </div>
            </div>

            <div className="agent-output-card">
              <div className="agent-label">Sample output for next agent</div>
              <p>{active.sample_output}</p>
            </div>

            {active.handoff && (
              <div className="agent-output-card">
                <div className="agent-label">Handoff to next worker</div>
                <p>{active.handoff}</p>
              </div>
            )}
            {active.blocker && (
              <div className="agent-warning-list"><div>{active.blocker}</div></div>
            )}

            {active.warnings?.length > 0 && (
              <div className="agent-warning-list">
                {active.warnings.map((warning) => <div key={warning}>{warning}</div>)}
              </div>
            )}

            {active.rules?.length > 0 && (
              <div className="agent-extra-card">
                <div className="agent-label">Rules / prompt logic</div>
                <ul>
                  {active.rules.map((rule) => <li key={rule}>{rule}</li>)}
                </ul>
              </div>
            )}

            {active.research_agent_prompt && (
              <div className="agent-extra-card">
                <div className="agent-label">Full research prompt / brief</div>
                <pre className="agent-prompt-readout">{active.research_agent_prompt}</pre>
              </div>
            )}

            {active.asset_analyser_prompt && (
              <div className="agent-extra-card">
                <div className="agent-label">Full Source/asset analyser prompt</div>
                <pre className="agent-prompt-readout">{active.asset_analyser_prompt}</pre>
              </div>
            )}

            {active.detailed_brief && Object.keys(active.detailed_brief).length > 0 && (
              <div className="agent-extra-card">
                <div className="agent-label">Detailed research output</div>
                <p>{active.detailed_brief.objective}</p>
                <div className="research-brief-grid">
                  <BriefList title="Content angles" items={(active.detailed_brief.content_angles || []).map((item) => `${item.angle}: ${item.why_it_matters}`)} />
                  <BriefList title="Hook library" items={active.detailed_brief.hook_library || []} />
                  <BriefList title="Format library" items={active.detailed_brief.format_library || []} />
                  <BriefList title="CTA library" items={active.detailed_brief.cta_library || []} />
                  <BriefList title="What to avoid" items={active.detailed_brief.what_to_avoid || []} />
                </div>
              </div>
            )}

            {active.research_markdown && (
              <div className="agent-extra-card agent-report-card">
                <div className="agent-label">Actual Research worker output</div>
                <code>{active.research_markdown_path}</code>
                <pre className="agent-markdown-report">{active.research_markdown}</pre>
              </div>
            )}

            {active.instagram_competitor_markdown && (
              <div className="agent-extra-card agent-report-card">
                <div className="agent-label">Instagram competitor research via Instaloader</div>
                <code>{active.instagram_competitor_markdown_path}</code>
                <div className="agent-label">JSON feed for Worker D</div>
                <code>{active.instagram_competitor_feed_path}</code>
                <pre className="agent-markdown-report">{active.instagram_competitor_markdown}</pre>
              </div>
            )}

            {active.asset_markdown && (
              <div className="agent-extra-card agent-report-card">
                <div className="agent-label">Actual Source/asset analyser output</div>
                <code>{active.asset_markdown_path}</code>
                <pre className="agent-markdown-report">{active.asset_markdown}</pre>
              </div>
            )}

            {active.content_picker_prompt && (
              <div className="agent-extra-card">
                <div className="agent-label">Content picker prompt</div>
                <pre className="agent-prompt-readout">{active.content_picker_prompt}</pre>
                <div className="picker-stats">
                  <span><strong>{active.asset_pool_count}</strong> assets scanned</span>
                  <span><strong>{active.lifestyle_pool_count}</strong> lifestyle assets</span>
                  <span><strong>{active.chosen_assets?.length || 0}</strong> chosen</span>
                </div>
                {active.lifestyle_gap && (
                  <div className="agent-warning-list">
                    <div><strong>Lifestyle gap:</strong> no lifestyle / on-face / model assets in the source pool.</div>
                    {active.lifestyle_gap_next_steps?.map((step) => <div key={step}>- {step}</div>)}
                  </div>
                )}
                {active.chosen_by_category && Object.keys(active.chosen_by_category).length > 0 && (
                  <div className="agent-label" style={{ marginTop: 8 }}>Chosen by category</div>
                )}
                {active.chosen_by_category && Object.keys(active.chosen_by_category).length > 0 && (
                  <ul>
                    {Object.entries(active.chosen_by_category).map(([k, v]) => (
                      <li key={k}>{k}: {v}</li>
                    ))}
                  </ul>
                )}
                {active.chosen_assets?.length > 0 && (
                  <div className="agent-label" style={{ marginTop: 8 }}>Chosen assets</div>
                )}
                {active.chosen_assets?.length > 0 && (
                  <ul>
                    {active.chosen_assets.map((name) => <li key={name}>{name}</li>)}
                  </ul>
                )}
                {active.content_picker_markdown && (
                  <details className="agent-report-card" style={{ marginTop: 8 }}>
                    <summary>Full picker markdown report</summary>
                    <pre className="agent-markdown-report">{active.content_picker_markdown}</pre>
                  </details>
                )}
              </div>
            )}

            {active.writer_prompt && (
              <div className="agent-extra-card">
                <div className="agent-label">Writer prompt</div>
                <pre className="agent-prompt-readout">{active.writer_prompt}</pre>
                <div className="picker-stats">
                  <span><strong>{active.draft_count}</strong> drafts</span>
                  <span><strong>{String(active.unique_hooks)}</strong> unique hooks</span>
                  <span><strong>{String(active.unique_ctas)}</strong> unique CTAs</span>
                </div>
                {active.drafts?.length > 0 && (
                  <details className="agent-report-card" style={{ marginTop: 8 }}>
                    <summary>Drafts (hooks / CTAs / edit plan)</summary>
                    {active.drafts.map((draft) => (
                      <div key={draft.asset_name} style={{ borderTop: '1px solid var(--border, #2a3650)', padding: '8px 0' }}>
                        <strong>{draft.asset_name}</strong>
                        <div><em>Hook:</em> {draft.hook}</div>
                        <div><em>CTA:</em> {draft.cta}</div>
                        {draft.edit_plan_steps?.length > 0 && (
                          <ul>
                            {draft.edit_plan_steps.map((step) => (
                              <li key={step.step}>
                                <code>{step.step}</code>: {step.detail}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ))}
                  </details>
                )}
                {active.writer_markdown && (
                  <details className="agent-report-card" style={{ marginTop: 8 }}>
                    <summary>Full writer markdown report</summary>
                    <pre className="agent-markdown-report">{active.writer_markdown}</pre>
                  </details>
                )}
              </div>
            )}

            {active.sources?.length > 0 && (
              <div className="agent-extra-card">
                <div className="agent-label">Sources checked</div>
                <div className="agent-source-list">
                  {active.sources.map((source) => (
                    <div key={`${source.title}-${source.url}`}>
                      <strong>{source.title}</strong>
                      <span>{source.query}</span>
                      <code>{source.url}</code>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {active.recommendations?.length > 0 && (
              <div className="agent-extra-card">
                <div className="agent-label">Recommendations passed forward</div>
                <ul>
                  {active.recommendations.map((item) => <li key={item}>{item}</li>)}
                </ul>
              </div>
            )}

            <div className="agent-metrics">
              <div>
                <strong>{active.metric}</strong>
                <span>{active.metric_label}</span>
              </div>
              <div>
                <strong>{active.output_exists ? 'yes' : 'no'}</strong>
                <span>output file exists</span>
              </div>
            </div>

            <div className="agent-next">
              <strong>Next agent uses this:</strong> {active.next_input}
            </div>
          </section>

          <section className="panel prompt-panel rise" style={{ animationDelay: '0.15s' }}>
            <div className="panel-head" style={{ paddingBottom: 8 }}>
              <h3>Prompt controls</h3>
            </div>
            <p className="faint" style={{ padding: '0 22px 12px', fontSize: 13 }}>
              This is where the flexible prompt editor will live. For safety, Dave can suggest changes now, but cannot silently change production prompts.
            </p>
            {flow.prompt_controls.map((control) => (
              <div className="prompt-control" key={control.key}>
                <div>
                  <strong>{control.label}</strong>
                  <code>{control.path}</code>
                  <span>{control.why_locked}</span>
                </div>
                <button className="btn btn-ghost btn-sm" disabled={!control.editable_now}>
                  {control.editable_now ? 'Edit' : 'Review only'}
                </button>
              </div>
            ))}
          </section>
        </div>
      )}

      {controlRoom && (
        <section className="panel prompt-panel rise" style={{ marginTop: 18 }}>
          <div className="panel-head" style={{ paddingBottom: 8 }}>
            <h3>Prompt & model control room</h3>
          </div>
          <p className="faint" style={{ padding: '0 22px 12px', fontSize: 13 }}>
            Edit one worker at a time. Saving creates a draft version; activating changes only that worker and records the version on future outputs.
          </p>
          <div className="prompt-control" style={{ display: 'block' }}>
            <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
              <select className="textarea" value={controlState.worker} onChange={(event) => selectPromptWorker(event.target.value)}>
                {controlRoom.workers.map((worker) => <option key={worker.key} value={worker.key}>{worker.key} · {worker.model}</option>)}
              </select>
              <span className="faint">Active: {selectedPromptWorker?.active_version || 'unknown'} · {selectedPromptWorker?.provider || 'unknown'}</span>
            </div>
            <textarea className="textarea" style={{ minHeight: 180, marginTop: 12, width: '100%' }} value={controlState.text} onChange={(event) => setControlState((current) => ({ ...current, text: event.target.value }))} />
            <div className="approval-actions" style={{ marginTop: 10 }}>
              <button className="btn btn-changes" onClick={savePrompt} disabled={controlState.status === 'saving' || !controlState.text.trim()}>Save draft version</button>
              {selectedPromptWorker?.versions?.filter((version) => version.status === 'draft').map((version) => (
                <button key={version.version} className="btn btn-approve" onClick={() => activateSelectedPrompt(version.version)} disabled={controlState.status === 'saving'}>Activate {version.version}</button>
              ))}
            </div>
            {controlState.message && <div className={`agent-run-message ${controlState.status}`}>{controlState.message}</div>}
            <details style={{ marginTop: 12 }}>
              <summary>Version history</summary>
              <ul>{selectedPromptWorker?.versions?.slice().reverse().map((version) => <li key={version.version}><strong>{version.version}</strong> · {version.status} · {version.author}</li>)}</ul>
            </details>
          </div>
        </section>
      )}
    </>
  )
}

function BriefList({ title, items }) {
  if (!items?.length) return null
  return (
    <div className="research-brief-list">
      <strong>{title}</strong>
      <ul>
        {items.map((item) => <li key={item}>{item}</li>)}
      </ul>
    </div>
  )
}
