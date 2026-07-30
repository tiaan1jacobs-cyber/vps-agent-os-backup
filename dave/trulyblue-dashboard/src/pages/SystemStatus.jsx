import { useContent } from '../store/ContentContext'
import PageHeader from '../components/layout/PageHeader'
import { formatDateTime, relativeTime } from '../lib/format'

// System health: Dave's agent status, publish mode, and integrations.
export default function SystemStatus() {
  const { system, loading } = useContent()
  if (loading || !system) return null

  const { dave, integrations, publish_mode, media_preflight } = system
  const issues = integrations.filter((i) => i.status === 'error')

  return (
    <>
      <PageHeader
        title="Status & Integrations"
        subtitle="Dave's health, publish safety mode, and every external connection."
      />

      {issues.length > 0 && (
        <div className="blocker-box rise" style={{ marginBottom: 20 }}>
          <strong>Action needed</strong>
          {issues.map((i) => (
            <div key={i.key} style={{ marginTop: 4 }}>
              {i.name}: {i.detail}
            </div>
          ))}
        </div>
      )}

      <div className="stat-grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
        <div className="panel stat-card rise">
          <span className="stat-accent" style={{ background: 'var(--green)' }} />
          <div className="stat-label">Dave agent</div>
          <div className="stat-value" style={{ fontSize: 26 }}>
            Online
          </div>
          <div className="stat-hint">
            {dave.version} · last run {relativeTime(dave.last_run)} · next{' '}
            {formatDateTime(dave.next_run)}
          </div>
        </div>
        <div className="panel stat-card rise" style={{ animationDelay: '0.05s' }}>
          <span
            className="stat-accent"
            style={{ background: publish_mode === 'dry_run' ? 'var(--blue-bright)' : 'var(--red)' }}
          />
          <div className="stat-label">Publish mode</div>
          <div className="stat-value" style={{ fontSize: 26 }}>
            {publish_mode === 'dry_run' ? 'Dry-run' : 'Live'}
          </div>
          <div className="stat-hint">
            {publish_mode === 'dry_run'
              ? 'Safety on — Dave rehearses publishes but nothing posts live.'
              : 'Live — approved & scheduled content posts automatically.'}
          </div>
        </div>
        <div className="panel stat-card rise" style={{ animationDelay: '0.1s' }}>
          <span className="stat-accent" style={{ background: 'var(--amber)' }} />
          <div className="stat-label">Work in progress</div>
          <div className="stat-value" style={{ fontSize: 26 }}>
            {dave.queue_depth} drafts
          </div>
          <div className="stat-hint">Being prepared for your next review</div>
        </div>
      </div>

      <section className="panel rise" style={{ animationDelay: '0.12s', marginBottom: 18 }}>
        <div className="panel-head" style={{ paddingBottom: 8 }}>
          <h3>Dave autopilot & self-learning</h3>
        </div>
        <div className="media-preflight-grid">
          <div><strong>{dave.autopilot?.enabled ? 'on' : 'waiting'}</strong><span>automatic local cycle</span></div>
          <div><strong>{dave.autopilot?.status || 'not run'}</strong><span>latest autopilot status</span></div>
          <div><strong>rolling</strong><span>learning refresh policy</span></div>
          <div><strong>{dave.autopilot?.analytics_refresh?.status || 'not_run'}</strong><span>analytics refresh last status</span></div>
          <div><strong>{dave.autopilot?.analytics_refresh?.analytics_count ?? '—'}</strong><span>analytics posts collected</span></div>
          <div><strong>{dave.autopilot?.analytics_refresh?.source || '—'}</strong><span>analytics source</span></div>
        </div>
        {dave.autopilot?.analytics_refresh?.blocker && (
          <div className="source-warning">Analytics blocker: {dave.autopilot.analytics_refresh.blocker}</div>
        )}
        <p className="preflight-note">
          Dave refreshes current strategy from new research, owner feedback and performance. Old evidence expires instead of becoming a fixed permanent rule. Live posting still requires your approval.
        </p>
        {dave.autopilot?.corrections?.map((item) => (
          <div className="source-warning" key={`${item.action}-${item.problem}`}>Auto-corrected: {item.action} — {item.reason}</div>
        ))}
      </section>

      <section className="panel rise" style={{ animationDelay: '0.15s', marginBottom: 18 }}>
        <div className="panel-head" style={{ paddingBottom: 8 }}>
          <h3>Media preflight before live posting</h3>
        </div>
        <div className="media-preflight-grid">
          <div>
            <strong>{media_preflight?.exact_assets ?? 0}</strong>
            <span>exact source assets</span>
          </div>
          <div>
            <strong>{media_preflight?.missing_exact_assets ?? 0}</strong>
            <span>missing exact assets</span>
          </div>
          <div>
            <strong>{media_preflight?.ready_for_live_media ? 'yes' : 'no'}</strong>
            <span>media ready for live</span>
          </div>
        </div>
        <p className="preflight-note">{media_preflight?.next_step}</p>
        {media_preflight?.missing_assets?.length > 0 && (
          <div className="preflight-missing-list">
            {media_preflight.missing_assets.map((asset) => <span key={asset}>{asset}</span>)}
          </div>
        )}
      </section>

      <section className="panel rise" style={{ animationDelay: '0.14s', marginBottom: 18 }}>
        <div className="panel-head" style={{ paddingBottom: 8 }}>
          <h3>Content memory & posting plan</h3>
        </div>
        <div className="media-preflight-grid">
          <div><strong>{system.content_intelligence?.asset_count ?? '—'}</strong><span>indexed assets</span></div>
          <div><strong>{system.content_intelligence?.reused_count ?? '—'}</strong><span>reused this cycle</span></div>
          <div><strong>{system.asset_usage_ledger?.recent_asset_count ?? '—'}</strong><span>recently used assets</span></div>
          <div><strong>{system.slot_strategy?.posts_per_day ?? 2}</strong><span>planned posts/day</span></div>
        </div>
        <p className="preflight-note">
          Dave classifies Drive content once, reuses unchanged intelligence, avoids recent assets, and assigns each selection to a Story or main-post slot.
        </p>
        {system.instagram_learning?.blocker && (
          <div className="source-warning">Instagram learning blocker: {system.instagram_learning.blocker}</div>
        )}
      </section>

      <section className="panel rise" style={{ animationDelay: '0.2s' }}>
        <div className="panel-head" style={{ paddingBottom: 8 }}>
          <h3>Integrations</h3>
        </div>
        {integrations.map((i) => (
          <div key={i.key} className="integration-row">
            <span className={`integ-light ${i.status}`} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="integ-name">{i.name}</div>
              <div className="integ-detail">{i.detail}</div>
            </div>
            <span className="mono faint" style={{ fontSize: 11 }}>
              {i.status}
            </span>
            {i.status === 'error' && <button className="btn btn-ghost btn-sm">Reconnect</button>}
          </div>
        ))}
      </section>

      <p className="faint rise" style={{ fontSize: 12.5, marginTop: 18 }}>
        Live local data from <span className="mono">GET /api/system</span>. Dave is running on this Mac; live posting remains approval-gated.
      </p>
    </>
  )
}
