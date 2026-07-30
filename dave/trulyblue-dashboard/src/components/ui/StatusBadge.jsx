import { statusLabel, clientStatusLabel } from '../../lib/status'

// Workflow status pill. `clientMode` swaps labels for friendlier wording.
export default function StatusBadge({ status, clientMode = false }) {
  return (
    <span className={`badge badge-${status}`}>
      <span className="dot" />
      {clientMode ? clientStatusLabel(status) : statusLabel(status)}
    </span>
  )
}
