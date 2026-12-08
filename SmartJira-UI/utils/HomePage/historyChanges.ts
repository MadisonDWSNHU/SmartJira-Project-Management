/** Read the latest backend change, preserving null when no comparison exists. */
export function latestProgressChange(
  changes?: Record<string, number | null>,
  startDate?: string,
  endDate?: string,
): { date: string; percent: number | null } | null {
  const date = Object.keys(changes ?? {})
    .filter(
      (day) =>
        /^\d{4}-\d{2}-\d{2}$/.test(day) &&
        (!startDate || day >= startDate) &&
        (!endDate || day <= endDate),
    )
    .sort()
    .at(-1)
  if (!date) return null
  const value = changes?.[date]
  return {
    date,
    // Backend changes are completion fractions, not relative percent growth.
    percent:
      typeof value === 'number' && Number.isFinite(value)
        ? Number((value * 100).toFixed(2))
        : null,
  }
}
