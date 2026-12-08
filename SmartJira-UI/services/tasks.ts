import { useAPI } from '@/composables/useAPI'
import type { TaskStatus } from '@/utils/TasksPage/taskStatus'

export type DaysLeftEntry = {
  status:
    | 'on_track'
    | 'at_risk'
    | 'overdue'
    | 'finished'
    | 'finished_late'
    | 'started_late'
  days: number | null
}

export type Predecessors = {
  predecessor_task_mapping_id: number | null
  task_id: number | null
  name: string | null
  dependency_type: string | null
  lag: number | null
}

export type TaskFormatted = {
  id?: number | string | null
  name?: string | null
  issue_key?: string | null
  issue_type?: string | null
  status?: string | null
  priority?: string | null
  jira_issue_id?: string | null
  parent_issue_id?: string | null
  task_id: number | null
  task_name?: string | null
  task_status?: TaskStatus | null
  task_priority?: string | null
  progress?: number | null
  last_progress?: number | null
  progress_change?: number | null
  indent_level?: number
  path?: string
  has_children?: boolean
  assignee?: string | null
  assignee_email?: string | null
  team?: string | null
  start_date?: string | null
  end_date?: string | null
  duration?: string | null
  actual_start?: string | null
  actual_end?: string | null
  actual_duration?: string | null
  planned_start?: string | null
  planned_end?: string | null
  planned_duration?: string | null
  baseline_start?: string | null
  baseline_end?: string | null
  days_left?: DaysLeftEntry[] | null
  story_points?: number | null
  predecessors?: Predecessors[] | null
}

export type AssigneeTaskMetrics = {
  completed_tasks: number
  in_progress_tasks: number
  blocked_tasks: number
  open_tasks: number
}

export type TaskCountHistory = {
  captured_at: string | null
  tasks_added: number | null
  completed_tasks: number | null
  total_tasks: number | null
}

export type TaskListResponse = {
  tasks: TaskFormatted[]
  number_of_tasks: number
  completed_task_count: number
  remaining_tasks_count: number
  in_progress_tasks_count: number
  open_tasks_count: number
  blocked_task_count: number
  average_duration?: number | null
  assignee_metrics: Record<string, AssigneeTaskMetrics>
  count_history?: TaskCountHistory[] | null
}

export async function getProjectTaskList(
  projectId: number,
): Promise<TaskListResponse> {
  const api = useAPI()
  const res = await api.get<TaskListResponse>(
    `/serialized/tasks-list/${projectId}`,
  )
  const metrics = res.data?.assignee_metrics
  if (!metrics || typeof metrics !== 'object' || Array.isArray(metrics)) {
    throw new Error('No assignee metrics found.')
  }
  return res.data
}

export type TaskWeightItem = {
  task_id: number
  task_name: string | null
  story_points: number | null
  actual_working_days: number | null
  planned_weight_percent: number | null
  actual_weight_percent: number | null
  weight_variance_percent: number | null
}

export type ProjectTaskWeightResponse = {
  project_id: number
  tasks: TaskWeightItem[]
}

export async function getProjectTaskWeights(
  projectId: number,
): Promise<ProjectTaskWeightResponse> {
  const api = useAPI()
  const response = await api.get<ProjectTaskWeightResponse>(
    `/serialized/task-weight/project/${projectId}`,
  )
  return response.data
}

export type TaskItem = TaskFormatted

export async function getTasksForProject(
  projectId: number,
): Promise<TaskItem[]> {
  return (await getProjectTaskList(projectId)).tasks
}
