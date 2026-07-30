// Single source of truth for workflow statuses.
// Mirrors the backend state machine: draft -> review -> approved -> scheduled -> posted | failed
// 'blocked' and 'rejected' are terminal side-states.

export const STATUS = {
  draft: { label: 'Draft', tone: 'draft', client: 'In preparation' },
  review: { label: 'Needs review', tone: 'review', client: 'Ready for your review' },
  approved: { label: 'Approved', tone: 'approved', client: 'Approved' },
  scheduled: { label: 'Scheduled', tone: 'scheduled', client: 'Scheduled' },
  posted: { label: 'Posted', tone: 'posted', client: 'Published' },
  failed: { label: 'Failed', tone: 'failed', client: 'Needs attention' },
  blocked: { label: 'Blocked', tone: 'blocked', client: 'On hold' },
  rejected: { label: 'Rejected', tone: 'rejected', client: 'Declined' },
}

export const statusLabel = (s) => STATUS[s]?.label ?? s
export const clientStatusLabel = (s) => STATUS[s]?.client ?? statusLabel(s)

export const POST_TYPES = ['reel', 'static', 'carousel', 'story']

export const POSTING_WINDOWS = [
  'Morning · 7–9 AM',
  'Midday · 11 AM–1 PM',
  'Evening · 6–9 PM',
  'Late · 9–11 PM',
]

export const GENERATION_MODES = {
  auto_remix: 'Auto remix',
  template_v2: 'Template v2',
  ugc_curation: 'UGC curation',
  product_render: 'Product render',
}

export const generationModeLabel = (m) => GENERATION_MODES[m] ?? m
