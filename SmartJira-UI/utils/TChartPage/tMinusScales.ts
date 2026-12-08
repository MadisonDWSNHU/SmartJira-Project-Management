import type { IScaleConfig } from '@svar-ui/vue-gantt'

const dayLabel = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
})
const monthLabel = new Intl.DateTimeFormat('en-US', {
  month: 'long',
  year: 'numeric',
})

export function targetDate(value: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null
  const [year, month, day] = value.split('-').map(Number)
  if (year === undefined || month === undefined || day === undefined)
    return null
  const date = new Date(year, month - 1, day)
  return date.getFullYear() === year &&
    date.getMonth() === month - 1 &&
    date.getDate() === day
    ? date
    : null
}

function isValidDate(value: unknown): value is Date {
  return value instanceof Date && Number.isFinite(value.getTime())
}

export function tDayLabel(date: Date, target: Date | null): string {
  if (!isValidDate(date) || !isValidDate(target)) return 'T\u2014'
  // Compare calendar dates in UTC so DST does not shift the day count.
  const calendarDay = (value: Date) =>
    Date.UTC(value.getFullYear(), value.getMonth(), value.getDate())
  const days = Math.round(
    (calendarDay(date) - calendarDay(target)) / 86_400_000,
  )
  if (days === 0) return 'T\u22120'
  return days < 0 ? `T\u2212${Math.abs(days)}` : `T+${days}`
}

function tHeaderCell(date: Date): string {
  return `tday-tick t-marker-cell t-marker-day-${date.getTime()}`
}

export function buildTMinusScales(
  view: string,
  target: Date | null,
): IScaleConfig[] {
  if (view === 'days') {
    return [
      {
        unit: 'day',
        step: 1,
        format: (date) => (date.getDay() === 1 ? dayLabel.format(date) : ''),
      },
      {
        unit: 'day',
        step: 1,
        // The start of Friday is halfway between the centers of adjacent Monday cells.
        format: (date) =>
          target && date.getDay() === 5 ? tDayLabel(date, target) : '',
        css: tHeaderCell,
      },
    ]
  }

  if (view === 'weeks') {
    return [
      {
        unit: 'month',
        step: 1,
        format: (date) => monthLabel.format(date),
      },
      {
        unit: 'week',
        step: 1,
        format: (date) => tDayLabel(date, target),
        css: tHeaderCell,
      },
    ]
  }

  if (view === 'quarters') {
    return [
      {
        unit: 'quarter',
        step: 1,
        format: (date) =>
          isValidDate(date)
            ? `Q${Math.floor(date.getMonth() / 3) + 1} ${date.getFullYear()}`
            : '',
      },
      {
        unit: 'quarter',
        step: 1,
        format: (date) => tDayLabel(date, target),
        css: tHeaderCell,
      },
    ]
  }

  return [
    {
      unit: 'month',
      step: 1,
      format: (date) => monthLabel.format(date),
    },
    {
      unit: 'month',
      step: 1,
      format: (date) => tDayLabel(date, target),
      css: tHeaderCell,
    },
  ]
}
