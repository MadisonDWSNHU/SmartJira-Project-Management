import { onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'
import { useSyncRefresh } from '~/composables/useSyncRefresh'
import { getProjectTaskList, type TaskListResponse } from '~/services/tasks'
import {
  getProjectHistoryAveragesForProject,
  getProjectTaskHistory,
  type ProjectHistoryResponse,
  type DailyTaskHistoryResponse,
} from '~/services/projects'
import { sixMonthWindow } from '~/utils/HomeIndividualProject/individualProjectOverview'

async function settleRequest<T>(
  source: string,
  request: () => Promise<T>,
): Promise<PromiseSettledResult<T> & { source: string }> {
  try {
    return { source, status: 'fulfilled', value: await request() }
  } catch (reason) {
    return { source, status: 'rejected', reason }
  }
}

export function useProjectOverview(projectId: Readonly<Ref<number>>) {
  const tasks = ref<TaskListResponse | null>(null)
  const history = ref<ProjectHistoryResponse | null>(null)
  const completions = ref<DailyTaskHistoryResponse | null>(null)
  const blocked = ref<DailyTaskHistoryResponse | null>(null)
  const today = ref(new Date())
  const loading = ref(true)
  const errors = ref<string[]>([])
  let requestVersion = 0
  let stopped = false
  let dayBoundaryTimer: ReturnType<typeof setTimeout> | undefined

  function scheduleDayBoundaryRefresh() {
    const now = new Date()

    // Use local calendar midnight so daylight saving changes are included.
    const midnight = new Date(
      now.getFullYear(),
      now.getMonth(),
      now.getDate() + 1,
    )
    dayBoundaryTimer = setTimeout(() => {
      scheduleDayBoundaryRefresh()
      void reload()
    }, midnight.getTime() - now.getTime())
  }

  async function reload() {
    if (stopped) return
    const version = ++requestVersion
    const id = projectId.value
    loading.value = true

    try {
      const now = new Date()
      const { daysBack } = sixMonthWindow(now)

      const results = await Promise.all([
        settleRequest('task totals', () => getProjectTaskList(id)),
        settleRequest('scope history', () =>
          getProjectHistoryAveragesForProject(id, 180),
        ),
        settleRequest('completion history', () =>
          getProjectTaskHistory(id, 'completion', daysBack),
        ),
        settleRequest('blocked history', () =>
          getProjectTaskHistory(id, 'blocked', 1),
        ),
      ])

      if (version !== requestVersion) return

      const [tasksResult, historyResult, completionResult, blockedResult] =
        results

      tasks.value =
        tasksResult.status === 'fulfilled' ? tasksResult.value : null
      history.value =
        historyResult.status === 'fulfilled' ? historyResult.value : null
      completions.value =
        completionResult.status === 'fulfilled' ? completionResult.value : null
      blocked.value =
        blockedResult.status === 'fulfilled' ? blockedResult.value : null
      errors.value = results.flatMap((result) =>
        result.status === 'rejected' ? [result.source] : [],
      )
      today.value = now
      return errors.value.length === 0
    } catch {
      if (version !== requestVersion) return
      errors.value = ['project data']
      return false
    } finally {
      if (version === requestVersion) loading.value = false
    }
  }

  watch(projectId, () => {
    tasks.value = null
    history.value = null
    completions.value = null
    blocked.value = null
    errors.value = []
    void reload()
  })

  onMounted(() => {
    scheduleDayBoundaryRefresh()
    void reload()
  })
  useSyncRefresh(reload)

  onBeforeUnmount(() => {
    stopped = true
    requestVersion++
    clearTimeout(dayBoundaryTimer)
    loading.value = false
  })

  return {
    tasks,
    history,
    completions,
    blocked,
    today,
    loading,
    errors,
    reload,
  }
}
