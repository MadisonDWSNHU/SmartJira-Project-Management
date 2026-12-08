/** Calendar-day distance, unaffected by daylight-saving time changes. */
export function calendarDaysBetween(start: Date, end: Date): number {
  return Math.round(
    (Date.UTC(end.getFullYear(), end.getMonth(), end.getDate()) -
      Date.UTC(start.getFullYear(), start.getMonth(), start.getDate())) /
      86400000,
  )
}

/** Resolve chart range identifiers to the calendar boundary displayed on the chart. */
export function historyRangeStartDate(range: number, today = new Date()): Date {
  if (range === 180)
    return new Date(today.getFullYear(), today.getMonth() - 5, 1)
  if (range === 365) return new Date(today.getFullYear(), 0, 1)
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate())
  start.setDate(start.getDate() - (range - 1))
  return start
}

/** 180 and 365 identify calendar ranges, not fixed request lookbacks. */
export function historyRequestDaysBack(
  range: number,
  today = new Date(),
): number {
  return range === 180 || range === 365
    ? calendarDaysBetween(historyRangeStartDate(range, today), today)
    : range
}
