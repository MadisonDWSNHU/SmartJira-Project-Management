import { useAPI } from '~/composables/useAPI'
import {
  overallHistoryRange,
  type OverallAverageResponse,
} from '~/utils/Projects/overallHistory'
import type {
  ProjectHistoryApiResponse,
  ProjectHistoryResponse,
} from '~/utils/Projects/projectHistory'
export type {
  ProjectHistoryApiResponse,
  ProjectHistoryResponse,
} from '~/utils/Projects/projectHistory'

export type OverviewProject = {
  id: number
  project_id: number
  project_name: string | null
  jira_project_key: string
  assignees: string[]
  project_start_date: string | null
  go_live_date: string | null
  project_health: 'green' | 'yellow' | 'red' | null
  current_progress?: number | null
  changed_since_last_sync?: number | null
  last_synced?: string | null
  time_until_next_sync?: number | null
  nextSyncDeadline?: number | null
}

export type OverviewResponse = {
  configured_projects: OverviewProject[]
  number_of_projects: number
}

export async function getProjectOverview(): Promise<OverviewResponse> {
  const api = useAPI()
  const res = await api.get<OverviewResponse>('/serialized/overview/all')
  const receivedAt = Date.now()
  return {
    ...res.data,
    configured_projects: res.data.configured_projects.map((project) => ({
      ...project,
      nextSyncDeadline:
        typeof project.time_until_next_sync === 'number' &&
        Number.isFinite(project.time_until_next_sync)
          ? receivedAt + Math.max(0, project.time_until_next_sync) * 1000
          : null,
    })),
  }
}

export async function getProjectHistoryAverages(
  daysBack: number,
): Promise<OverallAverageResponse> {
  const api = useAPI()
  const res = await api.get<OverallAverageResponse>(
    '/serialized/chart-data/overall-average-percent-complete',
    {
      params: { range: overallHistoryRange(daysBack) },
    },
  )
  return res.data
}

export async function getProjectDurationAverages(
  daysBack: number,
): Promise<OverallAverageResponse> {
  const api = useAPI()
  const res = await api.get<OverallAverageResponse>(
    '/serialized/chart-data/overall-average-duration',
    {
      params: { range: overallHistoryRange(daysBack) },
    },
  )
  return res.data
}

export type DailyTaskHistoryResponse = {
  daily_counts: Record<string, number>
}

export async function getProjectTaskHistory(
  projectId: number,
  kind: 'completion' | 'blocked',
  daysBack: number,
): Promise<DailyTaskHistoryResponse> {
  const api = useAPI()
  const response = await api.get<DailyTaskHistoryResponse>(
    `/serialized/project-history/${projectId}/${kind}-history`,
    { params: { amt_of_days_before_today: daysBack } },
  )
  return response.data
}

export async function getProjectHistoryAveragesForProject(
  projectId: number,
  daysBack: number,
): Promise<ProjectHistoryResponse> {
  const api = useAPI()
  const response = await api.get<ProjectHistoryApiResponse>(
    `/serialized/project-history/${projectId}`,
    {
      params: {
        range: overallHistoryRange(daysBack),
      },
    },
  )

  return {
    ...response.data,
    project_id: projectId,
  }
}
