type ScheduleTimeKind = 'datetime' | 'time' | 'duration'

// Timestamps use local time; schedule times retain their saved clock time.
export function formatScheduleTime(
  value: Date | string | null | undefined,
  kind: ScheduleTimeKind = 'datetime',
): { date: string; time: string } {
  const empty = { date: '--', time: '' }
  if (value === null || value === undefined || value === '') return empty

  if (kind === 'duration') {
    if (typeof value !== 'string') return empty
    const match = value
      .trim()
      .match(/^(?:(\d+)\s+days?,?\s*)?(\d+):([0-5]\d)(?::[0-5]\d(?:\.\d+)?)?$/i)
    if (!match) return empty

    // A countdown is elapsed hours and minutes, never an AM/PM clock time.
    const hours = Number(match[1] || 0) * 24 + Number(match[2])
    return { date: '--', time: `${hours}h ${Number(match[3])}m` }
  }

  let parsed: Date
  if (kind === 'time') {
    if (typeof value !== 'string') return empty
    const match = value
      .trim()
      .match(/^(\d{1,2}):([0-5]\d)(?::[0-5]\d(?:\.\d+)?)?\s*(AM|PM)?$/i)
    if (!match) return empty

    let hour = Number(match[1])
    const period = match[3]?.toUpperCase()
    if (period) {
      if (hour < 1 || hour > 12) return empty
      hour = (hour % 12) + (period === 'PM' ? 12 : 0)
    } else if (hour > 23) {
      return empty
    }
    parsed = new Date(2000, 0, 1, hour, Number(match[2]))
  } else if (value instanceof Date) {
    parsed = value
  } else {
    const normalized = value.trim().replace(' ', 'T')
    const withTimezone = /(?:z|[+-]\d{2}:?\d{2})$/i.test(normalized)
      ? normalized
      : `${normalized}Z`
    parsed = new Date(withTimezone)
  }

  return Number.isNaN(parsed.getTime())
    ? empty
    : {
        date:
          kind === 'time'
            ? '--'
            : parsed.toLocaleDateString(undefined, {
                month: 'short',
                day: 'numeric',
                year: 'numeric',
              }),
        time: parsed.toLocaleTimeString(undefined, {
          hour: 'numeric',
          minute: '2-digit',
          hour12: true,
        }),
      }
}
