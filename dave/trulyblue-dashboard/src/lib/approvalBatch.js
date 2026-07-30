function approvalTime(item) {
  const value = item?.created_at || item?.updated_at || ''
  const parsed = Date.parse(value)
  return Number.isFinite(parsed) ? parsed : 0
}

function approvalRunTime(item) {
  const parsedRunId = Date.parse(item?.run_id || '')
  return Number.isFinite(parsedRunId) ? parsedRunId : approvalTime(item)
}

export function latestApprovalBatch(approvals) {
  if (!Array.isArray(approvals) || approvals.length === 0) return []

  const newestByRun = new Map()
  for (const item of approvals) {
    if (!item?.run_id) continue
    newestByRun.set(item.run_id, Math.max(newestByRun.get(item.run_id) || 0, approvalRunTime(item)))
  }
  if (newestByRun.size === 0) return approvals.slice(0, 5)

  let latestRunId = ''
  let latestTime = -1
  for (const [runId, timestamp] of newestByRun) {
    if (timestamp > latestTime) {
      latestRunId = runId
      latestTime = timestamp
    }
  }
  return approvals.filter((item) => item.run_id === latestRunId)
}
