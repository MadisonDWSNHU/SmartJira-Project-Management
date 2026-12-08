import { useAPI } from '~/composables/useAPI'

type SyncResult = {
  updated_tasks: number
  skipped_tasks: number
  deleted_tasks: number
}

type SyncResponse = {
  detail: string
  result: SyncResult
}

type SyncAllResponse = {
  detail: string
  results: Record<string, SyncResult>
  errors: Record<string, string>
}

type SyncConfigureResponse = {
  detail: string
}

export type SyncProjectConfig = {
  id: number
  project_id: number
  jira_project_key: string
  jira_project_name: string | null
  last_synced: string | null
  sync_status: string
  sync_source: string | null
  sync_started_at: string | null
  sync_finished_at: string | null
  sync_heartbeat_at: string | null
  sync_time_one: string | null
  sync_time_two: string | null
  time_until_next_sync: string | null
}

export type JiraProject = {
  id: string
  key: string
  name: string
}

type UpdateGoLiveDateResponse = {
  project_id: number
  go_live_date: string | null
}

export async function getJiraProjects(): Promise<JiraProject[]> {
  const res = await useAPI().get<{ projects: JiraProject[] }>('/jira/projects')
  return res.data.projects
}

export async function getSyncProjectConfigs(): Promise<SyncProjectConfig[]> {
  const res = await useAPI().get<SyncProjectConfig[]>('/sync/project-config/')
  return res.data
}

export async function createProjectSyncConfig(
  projectId: number,
  syncTimeOne: string,
  syncTimeTwo?: string,
): Promise<SyncProjectConfig> {
  const res = await useAPI().post<SyncProjectConfig>(
    `/sync/project-config/${projectId}`,
    null,
    { params: { sync_time_one: syncTimeOne, sync_time_two: syncTimeTwo } },
  )
  return res.data
}

export async function updateProjectSyncConfig(
  projectConfigId: number,
  syncTimeOne?: string,
  syncTimeTwo?: string,
  clearSyncTimeTwo = false,
): Promise<SyncConfigureResponse> {
  const api = useAPI()
  const res = await api.put(`/sync/project-config/${projectConfigId}`, null, {
    params: {
      sync_time_one: syncTimeOne || undefined,
      sync_time_two: syncTimeTwo || undefined,
      ...(clearSyncTimeTwo ? { clear_sync_time_two: true } : {}),
    },
  })
  return res.data
}

export async function deleteProjectSyncConfig(
  projectConfigId: number,
): Promise<SyncConfigureResponse> {
  const api = useAPI()
  const res = await api.delete(`/sync/project-config/${projectConfigId}`)
  return res.data
}

export async function postSync(projectId: number): Promise<SyncResponse> {
  const api = useAPI()
  const res = await api.post('/sync', null, {
    params: {
      project_id: projectId,
    },
  })
  return res.data
}

export async function postSyncAll(): Promise<SyncAllResponse> {
  const api = useAPI()
  const res = await api.post('/sync/all', null)
  return res.data
}

export async function updateProjectGoLiveDate(
  projectId: number,
  goLiveDate: string | null,
): Promise<UpdateGoLiveDateResponse> {
  const api = useAPI()
  const res = await api.patch<UpdateGoLiveDateResponse>(
    `/serialized/projects/${projectId}/go-live-date`,
    { go_live_date: goLiveDate },
  )
  return res.data
}
