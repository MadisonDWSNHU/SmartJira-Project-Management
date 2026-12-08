import { useSyncStatusStore } from '~/stores/sync-status'
import { useAuthStore } from '@/stores/auth'
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from '#app'
import { getProjectOverview, type OverviewProject } from '~/services/projects'
import { updateProjectGoLiveDate } from '~/services/sync'
import { getApiErrorMessage } from '~/utils/Universal/api-errors'

type GoLiveDateSaves = {
  committedDate: string | null
  latestDate: string
  pending: Promise<void> | null
  settledRevision: number
}

export function useTChartProject() {
  const auth = useAuthStore()
  const route = useRoute()
  const router = useRouter()
  const projects = ref<OverviewProject[]>([])
  const project = ref<OverviewProject | null>(null)
  const goLiveDate = ref('')
  const error = ref('')
  let requestVersion = 0
  let saveRevision = 0
  let stopped = false
  const dateSaves = new Map<number, GoLiveDateSaves>()

  const selectedProjectId = computed({
    get() {
      const value = route.query.project_id
      if (value == null) return project.value?.project_id ?? null
      const id = Number(Array.isArray(value) ? value[0] : value)
      return Number.isSafeInteger(id) && id > 0 ? id : null
    },
    set(id: number | null) {
      if (id == null) return

      auth.selectedTChartProjectId = id

      void router.replace({
        query: { ...route.query, project_id: String(id) },
      })
    },
  })

  async function loadProject() {
    const version = ++requestVersion
    const saveRevisionAtLoad = saveRevision
    error.value = ''

    const response = await getProjectOverview()
    if (version !== requestVersion) return null

    projects.value = response.configured_projects.map((item) => {
      const saves = dateSaves.get(item.project_id)
      // A refresh can return a snapshot taken before an overlapping save.
      if (
        saves &&
        (saves.pending || saves.settledRevision > saveRevisionAtLoad)
      ) {
        return { ...item, go_live_date: saves.committedDate }
      }
      return item
    })

    const value = route.query.project_id
    const id = Number(Array.isArray(value) ? value[0] : value)

    const selected =
      value == null
        ? (projects.value.find(
            (item) => item.project_id === auth.selectedTChartProjectId,
          ) ?? projects.value[0])
        : projects.value.find((item) => item.project_id === id)

    project.value = selected ?? null
    const saves = selected && dateSaves.get(selected.project_id)
    goLiveDate.value = saves?.pending
      ? saves.latestDate
      : (selected?.go_live_date?.slice(0, 10) ?? '')

    if (selected) {
      auth.selectedTChartProjectId = selected.project_id
    }

    return selected ?? null
  }

  async function saveGoLiveDate(date: string) {
    const selectedProject = project.value
    if (
      stopped ||
      !auth.isAdmin ||
      !selectedProject ||
      selectedProjectId.value !== selectedProject.project_id
    ) {
      return
    }

    const { project_id: id } = selectedProject
    const existing = dateSaves.get(id)
    const saves: GoLiveDateSaves = existing?.pending
      ? existing
      : {
          committedDate: selectedProject.go_live_date ?? null,
          latestDate: date,
          pending: null,
          settledRevision: 0,
        }
    dateSaves.set(id, saves)
    saves.latestDate = date

    // Each project writes in edit order. Earlier successes still provide a
    // rollback date if a later edit fails.
    const previous = saves.pending ?? Promise.resolve()
    const pending: Promise<void> = previous.then(async () => {
      let saveError = ''
      try {
        const response = await updateProjectGoLiveDate(id, date || null)
        saves.committedDate = response.go_live_date
      } catch (err: unknown) {
        saveError = getApiErrorMessage(err, 'Unable to save the go-live date.')
      }

      if (saves.pending !== pending) return
      saves.pending = null
      saves.settledRevision = ++saveRevision
      if (stopped) return

      const savedProject = projects.value.find((item) => item.project_id === id)
      if (savedProject) savedProject.go_live_date = saves.committedDate
      if (project.value?.project_id !== id || selectedProjectId.value !== id)
        return

      goLiveDate.value = saves.committedDate?.slice(0, 10) ?? ''
      if (saveError) error.value = saveError
      else useSyncStatusStore().refreshCharts()
    })
    saves.pending = pending
    goLiveDate.value = date
    error.value = ''
    await pending
  }

  onBeforeUnmount(() => {
    stopped = true
    requestVersion++
  })

  return {
    projects,
    project,
    goLiveDate,
    selectedProjectId,
    error,
    loadProject,
    saveGoLiveDate,
  }
}
