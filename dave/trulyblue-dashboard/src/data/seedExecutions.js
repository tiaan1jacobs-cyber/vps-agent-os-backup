// Execution / publish attempt records — mirrors the future `executions` table.
// publish_mode: 'dry_run' | 'live'
// status: 'posted' | 'failed' | 'blocked'

const at = (dayOffset, hour, minute = 0) => {
  const d = new Date()
  d.setDate(d.getDate() + dayOffset)
  d.setHours(hour, minute, 0, 0)
  return d.toISOString()
}

export const seedExecutions = [
  {
    id: 'ex_1012',
    workflow_id: 'TB-0701-P1',
    asset_name: 'Cobalt Wayfarer — Launch Reel',
    platform: 'Instagram',
    publish_mode: 'live',
    status: 'posted',
    executed_at: at(-2, 19, 1),
    scheduled_for: at(-2, 19, 0),
    remote_post_id: 'ig_17895553028671',
    error: null,
    external_blocker: null,
  },
  {
    id: 'ex_1013',
    workflow_id: 'TB-0701-P2',
    asset_name: 'Pacific Aviator — Review Screenshot',
    platform: 'Instagram',
    publish_mode: 'live',
    status: 'posted',
    executed_at: at(-1, 12, 1),
    scheduled_for: at(-1, 12, 0),
    remote_post_id: 'ig_17895561440208',
    error: null,
    external_blocker: null,
  },
  {
    id: 'ex_1014',
    workflow_id: 'TB-0702-F1',
    asset_name: 'Horizon Sport — Teaser Story',
    platform: 'Instagram',
    publish_mode: 'live',
    status: 'failed',
    executed_at: at(-1, 19, 31),
    scheduled_for: at(-1, 19, 30),
    remote_post_id: null,
    error: 'Media upload timed out after 3 retries (video render exceeded 100MB story limit).',
    external_blocker: null,
  },
  {
    id: 'ex_1015',
    workflow_id: 'TB-0702-B1',
    asset_name: 'Miramar Round — TikTok Cut',
    platform: 'TikTok',
    publish_mode: 'live',
    status: 'blocked',
    executed_at: at(0, 7, 40),
    scheduled_for: at(0, 21, 30),
    remote_post_id: null,
    error: null,
    external_blocker: 'TikTok access token expired on Jul 1. Reconnect the TikTok account in Integrations to resume.',
  },
  {
    id: 'ex_1010',
    workflow_id: 'TB-0704-S2',
    asset_name: 'July 4th — Blue on Blue Static',
    platform: 'Instagram',
    publish_mode: 'dry_run',
    status: 'posted',
    executed_at: at(0, 6, 15),
    scheduled_for: at(1, 8, 0),
    remote_post_id: 'dryrun_preflight_ok',
    error: null,
    external_blocker: null,
  },
  {
    id: 'ex_1011',
    workflow_id: 'TB-0705-S1',
    asset_name: 'Marina Oversized — Poolside Reel',
    platform: 'Instagram',
    publish_mode: 'dry_run',
    status: 'posted',
    executed_at: at(0, 6, 16),
    scheduled_for: at(2, 19, 0),
    remote_post_id: 'dryrun_preflight_ok',
    error: null,
    external_blocker: null,
  },
  {
    id: 'ex_1004',
    workflow_id: 'TB-0628-P4',
    asset_name: 'Reef Rimless — Unboxing Reel',
    platform: 'Instagram',
    publish_mode: 'live',
    status: 'posted',
    executed_at: at(-5, 18, 30),
    scheduled_for: at(-5, 18, 30),
    remote_post_id: 'ig_17895512230944',
    error: null,
    external_blocker: null,
  },
  {
    id: 'ex_1003',
    workflow_id: 'TB-0627-P3',
    asset_name: 'Azure Cat-Eye — Beach Day Static',
    platform: 'Instagram',
    publish_mode: 'live',
    status: 'posted',
    executed_at: at(-6, 12, 0),
    scheduled_for: at(-6, 12, 0),
    remote_post_id: 'ig_17895501118820',
    error: null,
    external_blocker: null,
  },
]

// Current integration/system health — mirrors a future GET /api/system endpoint.
export const seedSystem = {
  dave: {
    state: 'online',
    last_run: at(0, 7, 15),
    next_run: at(0, 16, 0),
    queue_depth: 2,
    version: 'dave-agent v0.4.2',
  },
  publish_mode: 'dry_run',
  integrations: [
    { name: 'Instagram Graph API', key: 'instagram', status: 'connected', detail: 'Token valid · renews Aug 12' },
    { name: 'TikTok Content API', key: 'tiktok', status: 'error', detail: 'Access token expired Jul 1 — reconnect required' },
    { name: 'Asset CDN (R2)', key: 'cdn', status: 'connected', detail: '312 assets · 1.4 GB used' },
    { name: 'Render worker', key: 'render', status: 'connected', detail: 'Idle · last job 42s' },
    { name: 'FastAPI backend', key: 'api', status: 'standby', detail: 'Running in local mock mode — no backend attached' },
  ],
}
