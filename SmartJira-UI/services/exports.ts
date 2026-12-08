import { useAPI } from '@/composables/useAPI'

export async function overviewExportTXT() {
  const api = useAPI()
  const res = await api.get(`/serialized/overview/export/txt`, {
    responseType: 'blob',
  })
  return res
}

export async function overviewExportCSV() {
  const api = useAPI()
  const res = await api.get(`/serialized/overview/export/csv`, {
    responseType: 'blob',
  })
  return res
}

export async function overviewExportPDF() {
  const api = useAPI()
  const res = await api.get(`/serialized/overview/export/pdf`, {
    responseType: 'blob',
  })
  return res
}

export async function taskExportTXT(projectId: number) {
  const api = useAPI()
  const res = await api.get(`/serialized/tasks/export/txt`, {
    responseType: 'blob',
    params: {
      project_id: projectId,
    },
  })
  return res
}

export async function taskExportCSV(projectId: number) {
  const api = useAPI()
  const res = await api.get(`/serialized/tasks/export/csv`, {
    responseType: 'blob',
    params: {
      project_id: projectId,
    },
  })
  return res
}

export async function taskExportPDF(projectId: number) {
  const api = useAPI()
  const res = await api.get(`/serialized/tasks/export/pdf`, {
    responseType: 'blob',
    params: {
      project_id: projectId,
    },
  })
  return res
}
