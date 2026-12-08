import { normalizeTaskIds } from '../TasksPage/taskHighlights'

export type OverallHistoryRange = '1D' | '5D' | '1M' | '6M' | 'YTD'

export type TaskAddition = {
  timestamp: string
  task_id: number | string
  task_name?: string
}

export type OverallHistorySummary = {
  current: number | null
  previous: number | null
  change: number | null
  high: number | null
  low: number | null
  project_count: number
}

export type OverallAverageResponse = {
  range: OverallHistoryRange
  unit: string
  aggregation: string
  summary: OverallHistorySummary
  history: Array<{
    timestamp?: string
    date?: string
    average_progress?: number | null
    average_duration?: number | null
    project_count?: number
  }>
  scope_changes: Array<{ date: string; tasks_added: number | null }>
  projects_added: Array<{ date: string; project_id: number }>
  tasks_added: Array<{
    project_id: number
    tasks: number
    task_ids: Array<number | string>
    task_additions?: TaskAddition[]
  }>
}

export type HistoryEvent = {
  day: string
  timestamp?: string
  kind: 'projects' | 'tasks'
  count: number | null
  projects?: Array<{ projectId: number; count: number }>
}

export type OverallChartData = {
  points: Array<{ date: Date; day: string; value: number | null }>
  summary: OverallHistorySummary
  events: HistoryEvent[]
  projectAdditions: Array<{ day: string; projectId: number }>
  taskAdditions: Array<{
    projectId: number
    count: number
    taskIds: string[]
    tasks: Array<{ timestamp: string; taskId: string; taskName: string }>
    batches?: Array<{ timestamp: string; count: number; taskIds: string[] }>
  }>
}

export function overallHistoryRange(daysBack: number): OverallHistoryRange {
  const range = (
    { 1: '1D', 5: '5D', 30: '1M', 180: '6M', 365: 'YTD' } as const
  )[daysBack as 1 | 5 | 30 | 180 | 365]
  if (!range) throw new Error(`Unsupported history range: ${daysBack}`)
  return range
}

/** Keep the API's complete window, including hourly buckets across midnight. */
export function overallChartData(
  response: OverallAverageResponse,
  metric: 'progress' | 'duration',
): OverallChartData {
  const points = response.history
    .flatMap((point) => {
      const key = response.range === '1D' ? point.timestamp : point.date
      if (!key) return []
      const date = new Date(response.range === '1D' ? key : `${key}T00:00:00`)
      if (!Number.isFinite(date.getTime())) return []
      const value =
        metric === 'duration' ? point.average_duration : point.average_progress
      return [
        {
          date,
          day: key.slice(0, 10),
          value:
            typeof value === 'number' && Number.isFinite(value) ? value : null,
        },
      ]
    })
    .sort((a, b) => a.date.getTime() - b.date.getTime())

  const events: HistoryEvent[] = []
  const projectAdditions = [
    ...new Map(
      (response.projects_added ?? []).map(
        ({ date, project_id }) =>
          [
            `${date}:${project_id}`,
            { day: date, projectId: project_id },
          ] as const,
      ),
    ).values(),
  ].sort((a, b) => b.day.localeCompare(a.day))
  const projectCounts = new Map<string, number>()
  for (const { day } of projectAdditions)
    projectCounts.set(day, (projectCounts.get(day) ?? 0) + 1)
  for (const [day, count] of projectCounts) {
    events.push({ day, kind: 'projects', count })
  }
  const taskAdditions = (response.tasks_added ?? [])
    .map((project) => {
      const batches = new Map<
        number,
        { timestamp: string; count: number; taskIds: string[] }
      >()
      const seen = new Set<string>()
      const tasks: OverallChartData['taskAdditions'][number]['tasks'] = []
      for (const addition of project.task_additions ?? []) {
        const time = Date.parse(addition.timestamp)
        const id = normalizeTaskIds([addition.task_id])[0]
        if (!Number.isFinite(time) || !id || seen.has(id)) continue
        seen.add(id)
        tasks.push({
          timestamp: addition.timestamp,
          taskId: id,
          taskName: addition.task_name?.trim() || `Task ${id}`,
        })
        const batch = batches.get(time) ?? {
          timestamp: addition.timestamp,
          count: 0,
          taskIds: [],
        }
        batch.taskIds.push(id)
        batch.count++
        batches.set(time, batch)
      }
      return {
        projectId: project.project_id,
        count: Number.isFinite(project.tasks) ? project.tasks : 0,
        taskIds: normalizeTaskIds([...(project.task_ids ?? []), ...seen]),
        tasks: tasks.sort(
          (a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp),
        ),
        batches: [...batches.values()].sort(
          (a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp),
        ),
      }
    })
    .filter(({ count, taskIds }) => count > 0 || taskIds.length > 0)

  if (
    (response.tasks_added ?? []).some(
      (project) => project.task_additions !== undefined,
    )
  ) {
    const taskEvents = new Map<string, HistoryEvent>()
    for (const project of taskAdditions) {
      for (const batch of project.batches) {
        const day = batch.timestamp.slice(0, 10)
        const key =
          response.range === '1D' ? String(Date.parse(batch.timestamp)) : day
        const event: HistoryEvent = taskEvents.get(key) ?? {
          day,
          kind: 'tasks' as const,
          count: 0,
          timestamp: response.range === '1D' ? batch.timestamp : undefined,
          projects: [],
        }
        event.count = (event.count ?? 0) + batch.count
        const projects = event.projects!
        const existing = projects.find(
          (item) => item.projectId === project.projectId,
        )
        if (existing) existing.count += batch.count
        else projects.push({ projectId: project.projectId, count: batch.count })
        taskEvents.set(key, event)
      }
    }
    events.push(...taskEvents.values())
  } else {
    // Retain support for responses that only provide daily scope totals.
    const taskChanges = new Map<string, number | null>()
    for (const { date, tasks_added: count } of response.scope_changes ?? []) {
      if (count === null) {
        if (!taskChanges.has(date)) taskChanges.set(date, null)
      } else if (Number.isFinite(count)) {
        taskChanges.set(date, (taskChanges.get(date) ?? 0) + count)
      }
    }
    for (const [day, count] of taskChanges) {
      if (count !== 0) events.push({ day, kind: 'tasks', count })
    }
  }

  // Keep dated events visible even when the backend has no average for that day.
  if (response.range !== '1D') {
    for (const { day } of events) {
      if (points.some((point) => point.day === day)) continue
      const date = new Date(`${day}T00:00:00`)
      if (Number.isFinite(date.getTime()))
        points.push({ date, day, value: null })
    }
    points.sort((a, b) => a.date.getTime() - b.date.getTime())
  }
  return {
    points,
    summary: response.summary,
    events,
    projectAdditions,
    taskAdditions,
  }
}

export function historyEventLabel(event: HistoryEvent): string {
  const name = event.kind === 'projects' ? 'Projects' : 'Tasks'
  return event.count === null
    ? `${name} changed`
    : `${name} ${event.count > 0 ? '+' : ''}${event.count}`
}

export function historyEventMarkers(
  points: OverallChartData['points'],
  events: HistoryEvent[],
  hourly = false,
) {
  return events
    .flatMap((event) => {
      let index = points.findIndex((point) => point.day === event.day)
      // Place timestamped events between their hourly buckets.
      if (hourly && event.timestamp && points.length > 1) {
        const time = Date.parse(event.timestamp)
        const upper = points.findIndex((point) => point.date.getTime() >= time)
        if (upper === -1 || time < points[0]!.date.getTime()) return []
        const lower = Math.max(0, upper - 1)
        const start = points[lower]!.date.getTime()
        const end = points[upper]!.date.getTime()
        index = start === end ? upper : lower + (time - start) / (end - start)
      }
      return index === -1
        ? []
        : [
            {
              ...event,
              index,
              label: historyEventLabel(event),
              color: event.kind === 'projects' ? '#f2c25e' : '#52dfc5',
            },
          ]
    })
    .sort((a, b) => a.index - b.index)
}
