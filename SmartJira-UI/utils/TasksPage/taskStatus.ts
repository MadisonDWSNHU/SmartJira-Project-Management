import { UniColors } from '../Universal/colors'

/** Universal statuses returned by the serialized tasks API. */
export type TaskStatus =
  'completed' | 'open' | 'in_progress' | 'cancelled' | 'blocked'

type TaskStatusMeta = {
  label: string
  color: string
}

const TASK_STATUS_META = {
  completed: { label: 'Completed', color: UniColors['Uni-Completed'] },
  open: { label: 'Open', color: UniColors['Uni-Open'] },
  in_progress: {
    label: 'In Progress',
    color: UniColors['Uni-In-Progress'],
  },
  cancelled: { label: 'Cancelled', color: UniColors['Uni-Cancelled'] },
  blocked: { label: 'Blocked', color: UniColors['Uni-Blocked'] },
} as const satisfies Record<TaskStatus, TaskStatusMeta>

export function getTaskStatusMeta(status: TaskStatus): TaskStatusMeta {
  return TASK_STATUS_META[status]
}

export function findTaskStatusMeta(
  status?: string | null,
): TaskStatusMeta | undefined {
  if (status != null && Object.hasOwn(TASK_STATUS_META, status)) {
    return getTaskStatusMeta(status as TaskStatus)
  }
}
