// Consistent page header: title, subtitle, optional right-side actions.
export default function PageHeader({ title, subtitle, children }) {
  return (
    <header className="topbar rise">
      <div>
        <h1>{title}</h1>
        {subtitle && <p className="subtitle">{subtitle}</p>}
      </div>
      {children && <div className="topbar-actions">{children}</div>}
    </header>
  )
}
