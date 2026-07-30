import test from 'node:test'
import assert from 'node:assert/strict'

import { latestApprovalBatch } from '../src/lib/approvalBatch.js'

test('latest approval batch returns only records from the newest run', () => {
  const approvals = [
    { workflow_id: 'old-1', run_id: 'run-old', created_at: '2026-07-18T08:00:00+00:00', status: 'review' },
    { workflow_id: 'new-1', run_id: 'run-new', created_at: '2026-07-19T08:00:00+00:00', status: 'review' },
    { workflow_id: 'new-2', run_id: 'run-new', created_at: '2026-07-19T08:00:00+00:00', status: 'review' },
    { workflow_id: 'posted', run_id: 'run-posted', created_at: '2026-07-17T08:00:00+00:00', status: 'posted' },
  ]

  const batch = latestApprovalBatch(approvals)

  assert.deepEqual(batch.map((item) => item.workflow_id), ['new-1', 'new-2'])
})

test('latest approval batch is empty when there are no approvals', () => {
  assert.deepEqual(latestApprovalBatch([]), [])
})

test('ISO run id defines the newest batch even when an asset record was reused', () => {
  const approvals = [
    { workflow_id: 'previous', run_id: '2026-07-18T08:00:00+00:00', created_at: '2026-07-20T09:00:00+00:00' },
    { workflow_id: 'current', run_id: '2026-07-19T08:00:00+00:00', created_at: '2026-07-10T09:00:00+00:00' },
  ]

  assert.deepEqual(latestApprovalBatch(approvals).map((item) => item.workflow_id), ['current'])
})
