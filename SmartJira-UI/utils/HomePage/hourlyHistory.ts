/** Match offset-bearing timestamps by instant, including repeated DST hours. */
export function hourlyHistoryPoints(
  values: Record<string, number | null> = {},
  today = new Date(),
) {
  const start = new Date(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
    7,
  ).getTime()
  const end = new Date(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
    19,
  ).getTime()
  const points = new Map<number, number | null>()
  for (let time = start; time <= end; time += 3600000) points.set(time, null)
  for (const [timestamp, value] of Object.entries(values)) {
    const time = Date.parse(timestamp)
    if (time >= start && time <= end) points.set(time, value)
  }
  return [...points]
    .sort(([a], [b]) => a - b)
    .map(([time, value]) => ({ date: new Date(time), value }))
}

export function latestHourlyChange(
  changes: Record<string, number | null> = {},
  today = new Date(),
): number | null {
  const start = new Date(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
    7,
  ).getTime()
  const end = new Date(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
    19,
  ).getTime()
  const latest = Object.entries(changes)
    .map(([timestamp, value]) => ({ time: Date.parse(timestamp), value }))
    .filter(({ time }) => time >= start && time <= end)
    .sort((a, b) => a.time - b.time)
    .at(-1)?.value
  return typeof latest === 'number' && Number.isFinite(latest) ? latest : null
}
