import { IconSearch } from './Icons'

// Generic filter bar: search + segmented status tabs + extra selects.
// `segments`: [{ value, label, count }]
export default function FilterBar({
  search,
  onSearch,
  segments,
  segmentValue,
  onSegment,
  children,
}) {
  return (
    <div className="filter-bar rise">
      <div className="search">
        <IconSearch width={15} height={15} />
        <input
          className="input"
          placeholder="Search assets, hooks, workflow IDs…"
          value={search}
          onChange={(e) => onSearch(e.target.value)}
        />
      </div>

      {segments && (
        <div className="segments">
          {segments.map((s) => (
            <button
              key={s.value}
              className={segmentValue === s.value ? 'on' : ''}
              onClick={() => onSegment(s.value)}
            >
              {s.label}
              {s.count !== undefined && <span className="count">{s.count}</span>}
            </button>
          ))}
        </div>
      )}

      {children}
    </div>
  )
}
