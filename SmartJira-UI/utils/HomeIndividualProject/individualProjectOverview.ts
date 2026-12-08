import type { DailyTaskHistoryResponse } from '../../services/projects'
import type { TaskCountHistory, TaskListResponse } from '../../services/tasks'
import {
  projectHistoryChartData,
  type ProjectHistoryResponse,
} from '../Projects/projectHistory'

const HEALTH_META = {
  green: { label: 'On track' },
  yellow: { label: 'At risk' },
  red: { label: 'Off track' },
} as const

export function getProjectHealth(value: unknown) {
  const normalized = String(value ?? '')
    .trim()
    .toLowerCase()
  if (!Object.hasOwn(HEALTH_META, normalized)) return null

  const tone = normalized as keyof typeof HEALTH_META
  return { tone, label: HEALTH_META[tone].label }
}

export function formatProjectStartDate(startDate: string | null): string {
  if (!startDate) return '--'

  const date = new Date(`${startDate.slice(0, 10)}T00:00:00`)
  return Number.isNaN(date.getTime())
    ? '--'
    : date.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
}

export function completionPercent(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return '--'
  return `${(value * 100).toLocaleString(undefined, { maximumFractionDigits: 1 })}%`
}

export function projectDaysUntil(
  target: string | null,
  today: Date,
): number | null {
  if (!target) return null
  const targetDay = Date.parse(`${target.slice(0, 10)}T00:00:00Z`)
  if (!Number.isFinite(targetDay)) return null
  const todayDay = Date.UTC(
    today.getFullYear(),
    today.getMonth(),
    today.getDate(),
  )
  return Math.round((targetDay - todayDay) / 86_400_000)
}

export function dateKey(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
}

export function latestProjectProgress(
  values: Record<string, number> | null | undefined,
  today = new Date(),
): number | null {
  const cutoff = dateKey(today)
  const latest = Object.entries(values ?? {})
    .filter(
      ([date, value]) =>
        date.slice(0, 10) <= cutoff &&
        typeof value === 'number' &&
        Number.isFinite(value),
    )
    .sort(([a], [b]) => b.localeCompare(a))[0]
  return latest?.[1] ?? null
}

export function sixMonthWindow(today = new Date()) {
  const start = new Date(today.getFullYear(), today.getMonth() - 5, 1)
  const daysBack = Math.ceil(
    (Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) -
      Date.UTC(start.getFullYear(), start.getMonth(), 1)) /
      86400000,
  )
  return { start, daysBack }
}

export type BurnupPoint = {
  label: string
  date: string
  scope: number | null
  completed: number | null
  scopeChange: number | null
}

/** Plot the last five calendar days, ending today. Leave days before history blank.
 * Carry the last known totals forward; additions belong only to their capture day.
 */
export function buildBurnup(input: {
  countHistory: TaskCountHistory[] | null | undefined
  today?: Date
}): BurnupPoint[] {
  const today = input.today ?? new Date()
  const todayKey = dateKey(today)
  const isCount = (value: number | null): value is number =>
    typeof value === 'number' && Number.isFinite(value)
  const history = (input.countHistory ?? [])
    .flatMap((entry) => {
      if (
        typeof entry.captured_at !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}/.test(entry.captured_at) ||
        ![entry.total_tasks, entry.completed_tasks, entry.tasks_added].some(
          isCount,
        )
      )
        return []

      const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(entry.captured_at)
      // Date-only values denote a local calendar day, not UTC midnight.
      const captured = new Date(
        dateOnly ? `${entry.captured_at}T00:00:00` : entry.captured_at,
      )
      const capturedTime = captured.getTime()
      if (!Number.isFinite(capturedTime)) return []

      const capturedDay = dateOnly ? entry.captured_at : dateKey(captured)
      if (dateOnly && dateKey(captured) !== capturedDay) return []
      if (capturedDay > todayKey) return []

      return [{ ...entry, capturedDay, capturedTime }]
    })
    .sort((a, b) => a.capturedTime - b.capturedTime)
  if (!history.length) return []

  return Array.from({ length: 5 }, (_, index) => {
    // Calendar arithmetic keeps the window correct across month/year and DST boundaries.
    const day = new Date(
      today.getFullYear(),
      today.getMonth(),
      today.getDate() - 4 + index,
    )
    const cutoff = dateKey(day)
    const known = history.filter((entry) => entry.capturedDay <= cutoff)
    const scope =
      known.map((entry) => entry.total_tasks).findLast(isCount) ?? null
    const completed =
      known.map((entry) => entry.completed_tasks).findLast(isCount) ?? null
    const changes = known
      .filter((entry) => entry.capturedDay === cutoff)
      .map((entry) => entry.tasks_added)
      .filter(isCount)
    return {
      label: day.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
      }),
      date: cutoff,
      scope,
      completed,
      scopeChange: changes.length
        ? changes.reduce((sum, count) => sum + count, 0)
        : null,
    }
  })
}

function calculateScopeChange(points: readonly BurnupPoint[]): number | null {
  return points.reduce<number | null>(
    (sum, point) => (point.scopeChange ? (sum ?? 0) + point.scopeChange : sum),
    null,
  )
}

function formatDuration(value: number | null | undefined): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '--'

  const duration = value.toLocaleString('en-US', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
    useGrouping: false,
  })
  return `${duration} days`
}

type ProjectOverviewMetric = {
  label: string
  value: string
  tone: '' | 'warning' | 'negative' | 'positive'
  detail?: string
  historyMetric?: 'progress' | 'duration'
}

export function buildProjectOverviewMetrics(input: {
  tasks: TaskListResponse | null
  history: ProjectHistoryResponse | null
  completions: DailyTaskHistoryResponse | null
  blocked: DailyTaskHistoryResponse | null
  burnup: readonly BurnupPoint[]
  today: Date
}): ProjectOverviewMetric[] {
  const { tasks, history, completions, blocked, burnup, today } = input
  const scopeChange = calculateScopeChange(burnup)
  const todayKey = dateKey(today)

  return [
    {
      label: '% Complete',
      historyMetric: 'progress',
      value: completionPercent(
        history
          ? projectHistoryChartData(history, 'progress').summary.current
          : null,
      ),
      detail: tasks
        ? `${tasks.completed_task_count} of ${tasks.number_of_tasks} tasks completed`
        : 'Task totals unavailable',
      tone: '',
    },
    {
      label: 'Scope change',
      value:
        scopeChange === null
          ? '--'
          : `${scopeChange > 0 ? '+' : ''}${scopeChange} tasks`,
      tone: 'warning',
    },
    {
      label: 'Average duration',
      historyMetric: 'duration',
      value: formatDuration(tasks?.average_duration),
      tone: '',
    },
    {
      label: 'In Progress Tasks',
      value: String(tasks?.in_progress_tasks_count ?? '--'),
      tone: '',
    },
    {
      label: 'Blocked tasks today',
      value: blocked ? String(blocked.daily_counts[todayKey] ?? 0) : '--',
      tone: 'negative',
    },
    {
      label: 'Completed tasks today',
      value: completions
        ? String(completions.daily_counts[todayKey] ?? 0)
        : '--',
      tone: 'positive',
    },
  ]
}
