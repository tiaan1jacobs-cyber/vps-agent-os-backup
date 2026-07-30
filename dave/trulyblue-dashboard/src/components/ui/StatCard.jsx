// Dashboard stat card with a colored accent line.
export default function StatCard({ label, value, hint, color = 'var(--blue)', style }) {
  return (
    <div className="panel stat-card rise" style={style}>
      <span className="stat-accent" style={{ background: color }} />
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  )
}
