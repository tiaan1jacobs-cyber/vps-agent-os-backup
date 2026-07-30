import { IconCalendar } from './Icons'
import { toInputValue, fromInputValue } from '../../lib/format'

// Date/time picker row used on approval cards and in the drawer.
export default function ScheduleField({ value, onChange, label = 'Schedule' }) {
  return (
    <div>
      <div className="field-label">{label}</div>
      <div className="schedule-row">
        <IconCalendar width={15} height={15} style={{ color: 'var(--text-faint)', flexShrink: 0 }} />
        <input
          type="datetime-local"
          value={toInputValue(value)}
          onChange={(e) => onChange(fromInputValue(e.target.value))}
        />
      </div>
    </div>
  )
}
