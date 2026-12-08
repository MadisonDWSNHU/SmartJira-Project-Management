import {
  onScopeDispose,
  ref,
  shallowRef,
  watch,
  type Ref,
  type WatchSource,
} from 'vue'
import { useSyncRefresh } from '~/composables/useSyncRefresh'
// reload project hsitory when project id changes or when the user refreshes the page
export function useProjectHistory<T>(options: {
  request: (days: number) => Promise<T>
  sources: WatchSource[]
  enabled?: () => boolean
  errorMessage: () => string
  clearOnLoad?: boolean
  daysBack?: Ref<number>
}) {
  const daysBack = options.daysBack ?? ref(5)
  const history = shallowRef<T | null>(null)
  const loading = ref(false)
  const error = ref('')
  let requestVersion = 0
  let disposed = false
  const enabled = () => !disposed && (options.enabled?.() ?? true)

  async function loadHistory(days = daysBack.value) {
    if (!enabled()) return
    daysBack.value = days
    const version = ++requestVersion
    loading.value = true
    error.value = ''
    if (options.clearOnLoad !== false) history.value = null
    try {
      const response = await options.request(days)
      if (version === requestVersion) history.value = response
    } catch {
      if (version === requestVersion) error.value = options.errorMessage()
      return false
    } finally {
      if (version === requestVersion) loading.value = false
    }
  }

  watch(
    [...options.sources, enabled],
    () => {
      requestVersion++
      history.value = null
      error.value = ''
      loading.value = false
      if (enabled()) void loadHistory(options.daysBack ? daysBack.value : 5)
    },
    { immediate: true, flush: 'sync' },
  )
  useSyncRefresh(() => loadHistory())
  onScopeDispose(() => {
    disposed = true
    requestVersion++
  })

  return { daysBack, history, loading, error, loadHistory }
}
