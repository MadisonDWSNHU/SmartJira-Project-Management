import type { ITask } from '@svar-ui/vue-gantt'
import type { DaysLeftEntry, TaskFormatted } from '../../services/tasks'

type GanttBaseline = { start: Date; end: Date | null }
type TMinusGanttTask = ITask & {
  baseline: GanttBaseline | null
  scheduleDaysLeft: DaysLeftEntry[] | null | undefined
}

export type GanttTaskStatusFilter =
  | 'all'
  | 'late'
  | 'at_risk'
  | 'open'
  | 'in_progress'
  | 'dependency_conflicts'
  | 'completed'

const daysLeftStatusLabels: Record<DaysLeftEntry['status'], string> = {
  on_track: 'On track',
  at_risk: 'At risk',
  overdue: 'Overdue',
  finished: 'Finished',
  finished_late: 'Finished late',
  started_late: 'Started late',
}

const ganttIssueTypes = new Set(['epic', 'story', 'milestone'])

function getGanttIssueType(task: TaskFormatted) {
  const issueType = task.issue_type?.trim().toLowerCase() ?? ''
  return ganttIssueTypes.has(issueType) && task.task_status !== 'cancelled'
    ? issueType
    : null
}

function hasLateSchedule(entries: TaskFormatted['days_left']) {
  return entries?.some(({ status }) =>
    ['overdue', 'finished_late', 'started_late'].includes(status),
  )
}

function hasAtRiskSchedule(entries: TaskFormatted['days_left']) {
  return entries?.some(({ status }) => status === 'at_risk')
}

function formatDaysLeft(entries: TaskFormatted['days_left']): string {
  if (!entries?.length) return '—'

  return entries
    .map(({ days, status }) => {
      const label = daysLeftStatusLabels[status]
      return days == null ? label : `${days} (${label})`
    })
    .join(', ')
}

function calendarDate(value?: string | null): Date | null {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null
  const [year, month, day] = value.split('-').map(Number)
  const date = new Date(year, month - 1, day)
  return date.getFullYear() === year &&
    date.getMonth() === month - 1 &&
    date.getDate() === day
    ? date
    : null
}

function findGanttDependencyConflicts(tasks: TaskFormatted[]) {
  const tasksById = new Map(
    tasks
      .filter((task) => task.task_id != null)
      .map((task) => [String(task.task_id), task] as const),
  )
  const conflicts = new Set<string>()

  for (const [id, task] of tasksById) {
    const start = calendarDate(task.planned_start?.slice(0, 10))
    if (!start) continue

    for (const dependency of task.predecessors ?? []) {
      const type = dependency.dependency_type?.trim().toUpperCase() || 'FS'
      if (type !== 'FS' || dependency.task_id == null) continue

      const predecessor = tasksById.get(String(dependency.task_id))
      if (
        !predecessor ||
        predecessor === task ||
        predecessor.task_status === 'cancelled'
      ) {
        continue
      }

      const finish = calendarDate(predecessor.planned_end?.slice(0, 10))
      if (!finish) continue

      // Planned finishes are inclusive. A zero-lag successor starts the next day.
      finish.setDate(finish.getDate() + 1 + (dependency.lag ?? 0))
      if (start < finish) {
        conflicts.add(id)
        break
      }
    }
  }

  return conflicts
}

export function getTMinusScheduleCounts(tasks: TaskFormatted[]) {
  const conflicts = findGanttDependencyConflicts(tasks)
  const counts = { late: 0, atRisk: 0, dependencyConflicts: 0 }

  for (const task of tasks) {
    if (!getGanttIssueType(task)) continue

    if (hasLateSchedule(task.days_left)) counts.late++
    if (hasAtRiskSchedule(task.days_left)) counts.atRisk++
    if (task.task_id != null && conflicts.has(String(task.task_id))) {
      counts.dependencyConflicts++
    }
  }

  return counts
}

function taskBaseline(
  task: TaskFormatted,
  isMilestone: boolean,
): GanttBaseline | null {
  const start = calendarDate(task.baseline_start?.slice(0, 10))
  const finish = calendarDate(task.baseline_end?.slice(0, 10))

  if (isMilestone) {
    const date = finish ?? start
    return date ? { start: date, end: null } : null
  }

  if (!start || !finish || finish < start) return null
  const end = new Date(finish)
  end.setDate(end.getDate() + 1)
  return { start, end }
}

/** Build the shared grid and timeline rows */
export function buildTMinusGanttTasks(
  tasks: TaskFormatted[],
): TMinusGanttTask[] {
  const issues = tasks.flatMap((task, index) => {
    const issueType = getGanttIssueType(task)
    if (!issueType) return []

    return [{
      task,
      id: String(task.task_id ?? `row-${index}`),
      issueType,
    }]
  })

  const issuesByReference = new Map<string, (typeof issues)[number]>()

  for (const issue of issues) {
    if (issue.task.jira_issue_id != null) {
      issuesByReference.set(String(issue.task.jira_issue_id), issue)
    }
    if (issue.task.issue_key) {
      issuesByReference.set(issue.task.issue_key, issue)
    }
  }

  const rowsWithParents = issues.map((issue) => {
    const parentReference = issue.task.parent_issue_id
    const parentIssue = parentReference == null
      ? undefined
      : issuesByReference.get(String(parentReference))

    return {
      ...issue,
      parent: parentIssue && parentIssue.id !== issue.id ? parentIssue.id : 0,
    }
  })

  const childrenByParent = new Map<string | number, typeof rowsWithParents>()

  for (const row of rowsWithParents) {
    const children = childrenByParent.get(row.parent) ?? []
    children.push(row)
    childrenByParent.set(row.parent, children)
  }

  const rows = rowsWithParents.map((row) => {
    const children = childrenByParent.get(row.id) ?? []
    const stories = children.filter(({ issueType }) => issueType === 'story')
    const completed = stories.filter(
      ({ task }) => task.task_status === 'completed',
    ).length

    return {
      ...row,
      hasIncludedChildren: children.length > 0,
      completion: row.issueType === 'epic' ? `${completed}/${stories.length}` : null,
    }
  })
  const dates = rows.map(({ task, issueType }) => {
    const start = calendarDate(task.planned_start?.slice(0, 10))
    const finish = calendarDate(task.planned_end?.slice(0, 10))

    if (issueType === 'milestone') {
      const date = finish ?? start
      if (!date) return null
      const milestoneDate = finish ? task.planned_end : task.planned_start
      return { start: date, end: date, milestoneDate }
    }

    if (!start || !finish || finish < start) return null

    const end = new Date(finish)
    end.setDate(end.getDate() + 1)
    return { start, end }
  })
  // Invisible placeholders keep grid rows visible without timeline bars. Their
  // internal dates share the earliest real task date so they don't widen the scale.
  const anchor =
    dates.reduce<Date | null>(
      (earliest, date) =>
        date && (!earliest || date.start < earliest) ? date.start : earliest,
      null,
    ) ?? new Date(new Date().setHours(0, 0, 0, 0))

  return rows.map(({ task, id, parent, issueType, completion, hasIncludedChildren }, index) => {
    const date = dates[index]
    const placeholderEnd = new Date(anchor)
    placeholderEnd.setDate(placeholderEnd.getDate() + 1)
    const type =
      issueType === 'epic'
        ? 'summary'
        : issueType === 'milestone'
          ? 'milestone'
          : 'task'
    return {
      ...task,
      ...(date?.milestoneDate && {
        planned_start: date.milestoneDate,
        planned_end: date.milestoneDate,
      }),
      epic_completion: completion,
      days_left: formatDaysLeft(task.days_left),
      scheduleDaysLeft: task.days_left,
      assignee: task.assignee ?? '',
      start_date: task.start_date ?? '',
      end_date: task.end_date ?? '',
      task_status: task.task_status ?? '',
      id,
      text: task.task_name ?? '',
      start: new Date(date?.start ?? anchor),
      end: date?.end ?? placeholderEnd,
      // API durations are display strings. Let SVAR derive its numeric duration
      // from our dates; passing the string can override end with Invalid Date.
      duration: undefined,
      parent,
      open: hasIncludedChildren,
      type: date ? type : 'undated',
      baseline: date ? taskBaseline(task, type === 'milestone') : null,
      progress: Math.min(100, Math.max(0, task.progress ?? 0)),
    }
  })
}

export function filterTMinusGanttTasks<Row extends TMinusGanttTask>(
  rows: Row[],
  searchQuery: string,
  filter: GanttTaskStatusFilter,
  tasks: TaskFormatted[],
): Row[] {
  const query = searchQuery.trim().toLowerCase()
  if (!query && filter === 'all') return rows

  const dependencyConflicts =
    filter === 'dependency_conflicts'
      ? findGanttDependencyConflicts(tasks)
      : undefined

  function matchesFilter(row: Row) {
    switch (filter) {
      case 'all':
        return true
      case 'late':
        return hasLateSchedule(row.scheduleDaysLeft)
      case 'at_risk':
        return hasAtRiskSchedule(row.scheduleDaysLeft)
      case 'dependency_conflicts':
        return dependencyConflicts?.has(String(row.id))
      default:
        return row.task_status === filter
    }
  }

  const rowsById = new Map(rows.map((row) => [row.id, row] as const))
  const visibleIds = new Set<string | number>()
  const expandedParentIds = new Set<string | number>()

  for (const row of rows) {
    const name = (row.task_name ?? '').toLowerCase()
    const key = (row.issue_key ?? '').toLowerCase()
    if (
      row.id == null ||
      (!name.includes(query) && !key.includes(query)) ||
      !matchesFilter(row)
    ) {
      continue
    }
    visibleIds.add(row.id)

    let parentId = row.parent
    while (parentId != null && parentId !== 0 && !expandedParentIds.has(parentId)) {
      const parent = rowsById.get(parentId)
      if (!parent) break

      visibleIds.add(parentId)
      expandedParentIds.add(parentId)
      parentId = parent.parent
    }
  }

  return rows
    .filter((row) => row.id != null && visibleIds.has(row.id))
    .map((row) =>
      row.id != null && expandedParentIds.has(row.id)
        ? { ...row, open: true }
        : row,
    )
}
