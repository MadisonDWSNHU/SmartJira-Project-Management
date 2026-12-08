import { useAPI } from '@/composables/useAPI'

export type TotalEstimateProjectListResponse = {
  project_ids: number[]
}

export async function addHistogramProject(projectId: number) {
  const api = useAPI()
  const res = await api.post(
    `/serialized/histogram/total_estimate_list/${projectId}/add`,
  )
  return res.data
}

export async function removeHistogramProject(projectId: number) {
  const api = useAPI()
  const res = await api.delete(
    `/serialized/histogram/total_estimate_list/${projectId}/remove`,
  )
  return res.data
}

export async function getHistogramProjects(): Promise<TotalEstimateProjectListResponse> {
  const api = useAPI()
  const res = await api.get('/serialized/histogram/total_estimate_list')
  return res.data
}
