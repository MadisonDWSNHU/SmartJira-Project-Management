import type { TaskListResponse } from '../../services/tasks'
import { UniColors } from '../Universal/colors'

/** Group only leaf tasks so parent rows stay out of the burnup status lists. */
export function buildBurnupTaskGroups(tasks: TaskListResponse['tasks']) {
  const leafTasks = tasks.filter((task) => !task.has_children)

  return [
    {
      key: 'in_progress',
      title: 'In Progress',
      color: UniColors['Uni-In-Progress'],
      tasks: leafTasks.filter((task) => task.task_status === 'in_progress'),
    },
    {
      key: 'open',
      title: 'Open',
      color: UniColors['Uni-Open'],
      tasks: leafTasks.filter((task) => task.task_status === 'open'),
    },
    {
      key: 'blocked',
      title: 'Blocked',
      color: UniColors['Uni-Blocked'],
      tasks: leafTasks.filter((task) => task.task_status === 'blocked'),
    },
  ] as const
}
