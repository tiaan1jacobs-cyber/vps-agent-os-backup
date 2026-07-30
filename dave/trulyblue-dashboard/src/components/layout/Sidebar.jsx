import { NavLink } from 'react-router-dom'
import { useContent } from '../../store/ContentContext'
import { relativeTime } from '../../lib/format'
import {
  IconGlasses,
  IconGrid,
  IconInbox,
  IconCalendar,
  IconHistory,
  IconUsers,
  IconPulse,
  IconLayers,
} from '../ui/Icons'

export default function Sidebar() {
  const { approvals, system } = useContent()
  const reviewCount = approvals.filter((a) => a.status === 'review').length

  const link = (to, icon, label, count) => (
    <NavLink to={to} end={to === '/'} className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
      {icon}
      {label}
      {count > 0 && <span className="count">{count}</span>}
    </NavLink>
  )

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">
          <IconGlasses width={19} height={19} style={{ color: '#fff' }} />
        </div>
        <div>
          <div className="brand-name">
            Truly<span>Blue</span>
          </div>
          <div className="brand-sub">Dave · Marketing Ops</div>
        </div>
      </div>

      <nav>
        <div className="nav-section">Overview</div>
        {link('/', <IconGrid width={16} height={16} />, 'Dashboard')}

        <div className="nav-section">Content</div>
        {link('/approvals', <IconInbox width={16} height={16} />, 'Approvals', reviewCount)}
        {link('/queue', <IconCalendar width={16} height={16} />, 'Queue & Schedule')}
        {link('/history', <IconHistory width={16} height={16} />, 'Publish History')}

        <div className="nav-section">Share</div>
        {link('/client', <IconUsers width={16} height={16} />, 'Client Review')}

        <div className="nav-section">System</div>
        {link('/agents', <IconLayers width={16} height={16} />, 'Agent Flow')}
        {link('/talk', <IconUsers width={16} height={16} />, 'Talk to Dave')}
        {link('/system', <IconPulse width={16} height={16} />, 'Status & Integrations')}
      </nav>

      <div className="sidebar-footer">
        <div className="user-chip">
          <div className="avatar" style={{ background: 'linear-gradient(135deg, #1c3a8f, #2f6bff)' }}>
            D
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>
              Dave{' '}
              <span
                style={{
                  display: 'inline-block',
                  width: 7,
                  height: 7,
                  borderRadius: '50%',
                  background: 'var(--green)',
                  marginLeft: 3,
                }}
              />
            </div>
            <div className="mono faint" style={{ fontSize: 10.5 }}>
              {system ? `last run ${relativeTime(system.dave.last_run)}` : 'connecting…'}
            </div>
          </div>
        </div>
        <div className="user-chip">
          <div className="avatar">T</div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>Tiaan</div>
            <div className="mono faint" style={{ fontSize: 10.5 }}>
              Operator
            </div>
          </div>
        </div>
      </div>
    </aside>
  )
}
