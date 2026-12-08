export function taskSelectionKey(task: {
  task_id?: number | string | null
}): string | null {
  const taskId = task.task_id
  if (taskId == null) return null

  return `task:${taskId}`
}

export function normalizeTaskIds(
  values: Array<number | string> = [],
): string[] {
  return [
    ...new Set(values.map(String).filter((value) => /^[1-9]\d*$/.test(value))),
  ]
}

export function taskIdsFromQuery(
  value: string | (string | null)[] | null | undefined,
): Set<string> {
  const text = Array.isArray(value)
    ? value.filter(Boolean).join(',')
    : (value ?? '')
  return new Set(normalizeTaskIds(text.split(',')))
}

export function isHighlightedTask(
  task: { task_id?: number | string | null },
  ids: Set<string>,
): boolean {
  return task.task_id != null && ids.has(String(task.task_id))
}
