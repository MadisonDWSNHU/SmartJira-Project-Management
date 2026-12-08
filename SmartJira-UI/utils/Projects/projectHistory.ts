import type {
  OverallChartData,
  OverallHistoryRange,
  HistoryEvent,
  TaskAddition,
} from './overallHistory'
import { normalizeTaskIds } from '../TasksPage/taskHighlights'

export type ProjectHistoryPoint = {
  date?: string
  timestamp?: string
  percent_complete: number | null
  average_duration: number | null
  last_percent_complete: number | null
  last_average_duration: number | null
  changed_percent_complete: number | null
  changed_average_duration: number | null
}

export type ProjectHistoryApiResponse = {
  range: OverallHistoryRange
  unit: string
  history: ProjectHistoryPoint[]
  tasks_added: Array<{
    timestamp: string
    tasks: number | null
    task_ids: Array<number | string>
    task_additions?: TaskAddition[]
  }>
}

export type ProjectHistoryResponse = ProjectHistoryApiResponse & {
  project_id: number
}

/** Aggregate actual task-addition events by their report date for the overview/burnup. */
export function projectTaskChanges(
  history: ProjectHistoryApiResponse,
): Record<string, number | null> {
  const changes: Record<string, number | null> = {}
  for (const event of history.tasks_added) {
    if (!Number.isFinite(Date.parse(event.timestamp))) continue
    const day = event.timestamp.slice(0, 10)
    if (event.tasks === null) {
      if (!(day in changes)) changes[day] = null
    } else if (Number.isFinite(event.tasks)) {
      changes[day] = (changes[day] ?? 0) + event.tasks
    }
  }
  return changes
}

/** Use every returned bucket and its explicit previous/change fields, including nulls. */
export function projectHistoryChartData(
  history: ProjectHistoryResponse,
  metric: 'progress' | 'duration',
): OverallChartData {
  const duration = metric === 'duration'
  const finite = (value: number | null | undefined) =>
    typeof value === 'number' && Number.isFinite(value) ? value : null
  const entries = history.history
    .flatMap((record) => {
      const key = history.range === '1D' ? record.timestamp : record.date
      if (!key) return []
      const date = new Date(history.range === '1D' ? key : `${key}T00:00:00`)
      return Number.isFinite(date.getTime())
        ? [
            {
              record,
              point: {
                date,
                day: key.slice(0, 10),
                value: finite(
                  duration ? record.average_duration : record.percent_complete,
                ),
              },
            },
          ]
        : []
    })
    .sort((a, b) => a.point.date.getTime() - b.point.date.getTime())
  const points = entries.map((entry) => entry.point)
  const latest = entries.at(-1)?.record
  const values = points.flatMap((point) =>
    point.value === null ? [] : [point.value],
  )
  const events: HistoryEvent[] = history.tasks_added.flatMap((event) => {
    if (
      !Number.isFinite(Date.parse(event.timestamp)) ||
      event.tasks === null ||
      !Number.isFinite(event.tasks) ||
      event.tasks === 0
    )
      return []
    return [
      {
        day: event.timestamp.slice(0, 10),
        timestamp: event.timestamp,
        kind: 'tasks' as const,
        count: event.tasks,
      },
    ]
  })
  if (history.range !== '1D') {
    for (const event of events) {
      if (!points.some((point) => point.day === event.day))
        points.push({
          date: new Date(`${event.day}T00:00:00`),
          day: event.day,
          value: null,
        })
    }
    points.sort((a, b) => a.date.getTime() - b.date.getTime())
  }
  const taskIds = normalizeTaskIds(
    history.tasks_added.flatMap((event) => [
      ...(event.task_ids ?? []),
      ...(event.task_additions ?? []).map((task) => task.task_id),
    ]),
  )
  const count = history.tasks_added.reduce(
    (sum, event) => sum + (finite(event.tasks) ?? 0),
    0,
  )
  const tasks = new Map<
    string,
    OverallChartData['taskAdditions'][number]['tasks'][number]
  >()
  for (const event of history.tasks_added) {
    for (const task of event.task_additions ?? []) {
      const taskId = normalizeTaskIds([task.task_id])[0]
      if (
        !taskId ||
        !Number.isFinite(Date.parse(task.timestamp)) ||
        tasks.has(taskId)
      )
        continue
      tasks.set(taskId, {
        timestamp: task.timestamp,
        taskId,
        taskName: task.task_name?.trim() || `Task ${taskId}`,
      })
    }
  }
  return {
    points,
    summary: {
      current: finite(
        duration ? latest?.average_duration : latest?.percent_complete,
      ),
      previous: finite(
        duration
          ? latest?.last_average_duration
          : latest?.last_percent_complete,
      ),
      change: finite(
        duration
          ? latest?.changed_average_duration
          : latest?.changed_percent_complete,
      ),
      high: values.length ? Math.max(...values) : null,
      low: values.length ? Math.min(...values) : null,
      project_count: values.length ? 1 : 0,
    },
    events,
    projectAdditions: [],
    taskAdditions:
      count > 0 || taskIds.length
        ? [
            {
              projectId: history.project_id,
              count,
              taskIds,
              tasks: [...tasks.values()].sort(
                (a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp),
              ),
            },
          ]
        : [],
  }
}
