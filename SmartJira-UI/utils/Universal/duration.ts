/** Normalize backend values such as "2.0", "2d", or "-0.25d" to days. */
export function durationInDays(
  value: string | number | null | undefined,
): number | null {
  if (value === null || value === undefined) return null
  const text = String(value).trim().replace(/d$/i, '').trim()
  if (!text) return null
  const days = Number(text)
  return Number.isFinite(days) ? days : null
}

export function durationSeries(
  values: Record<string, string | number | null>,
): Record<string, number | null> {
  return Object.fromEntries(
    Object.entries(values).map(([date, value]) => [
      date,
      durationInDays(value),
    ]),
  )
}
