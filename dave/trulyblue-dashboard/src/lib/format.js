// Date/number formatting helpers shared across pages.

const DAY_MS = 86_400_000

export function formatDateTime(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatDate(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
  })
}

export function formatTime(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString('en-US', {
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function relativeTime(iso) {
  if (!iso) return '—'
  const diff = Date.now() - new Date(iso).getTime()
  const future = diff < 0
  const abs = Math.abs(diff)
  const mins = Math.round(abs / 60_000)
  const hours = Math.round(abs / 3_600_000)
  const days = Math.round(abs / DAY_MS)
  let span
  if (mins < 1) span = 'just now'
  else if (mins < 60) span = `${mins}m`
  else if (hours < 24) span = `${hours}h`
  else span = `${days}d`
  if (span === 'just now') return span
  return future ? `in ${span}` : `${span} ago`
}

export function dayKey(iso) {
  const d = new Date(iso)
  return d.toISOString().slice(0, 10)
}

export function dayHeading(isoDate) {
  const today = dayKey(new Date().toISOString())
  const tomorrow = dayKey(new Date(Date.now() + DAY_MS).toISOString())
  if (isoDate === today) return 'Today'
  if (isoDate === tomorrow) return 'Tomorrow'
  return new Date(`${isoDate}T12:00:00`).toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
  })
}

export function isToday(iso) {
  return iso && dayKey(iso) === dayKey(new Date().toISOString())
}

// datetime-local input value <-> ISO string
export function toInputValue(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function fromInputValue(value) {
  return value ? new Date(value).toISOString() : null
}
