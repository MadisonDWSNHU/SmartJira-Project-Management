import { onMounted, onBeforeUnmount, watch } from 'vue'
import { useSyncStatusStore } from '~/stores/sync-status'

type Monitor = {
  consumers: number
  timer?: ReturnType<typeof setTimeout>
  stopped: boolean
  cleanup: () => void
}
const monitors = new WeakMap<object, Monitor>()

/** Share metadata checks; retry failed loads independently of sync changes. */
export function useSyncRefresh(
  refresh: () => void | boolean | Promise<unknown>,
  options: { immediate?: boolean } = {},
) {
  const sync = useSyncStatusStore()
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let retryDelay = 30000
  let requestVersion = 0
  let stopped = false

  // A callback may return false for a handled failure, or reject.
  const reload = async () => {
    if (stopped) return
    const version = ++requestVersion
    clearTimeout(retryTimer)
    let failed = false
    try {
      failed = (await refresh()) === false
    } catch {
      failed = true
    }
    if (stopped || version !== requestVersion) return
    if (failed) {
      retryTimer = setTimeout(() => {
        void reload()
      }, retryDelay)
      retryDelay = Math.min(retryDelay * 2, 300000)
    } else {
      retryDelay = 30000
    }
  }
  watch(
    () => sync.dataRevision,
    () => {
      void reload()
    },
  )

  onMounted(() => {
    if (options.immediate) void reload()
    const existing = monitors.get(sync)
    if (existing) {
      existing.consumers++
      return
    }
    const monitor: Monitor = { consumers: 1, stopped: false, cleanup: () => {} }
    monitors.set(sync, monitor)
    let checking = false
    const check = async () => {
      if (monitor.stopped || checking) return
      clearTimeout(monitor.timer)
      checking = true
      try {
        await sync.checkForChanges()
      } catch {
        /* Keep current data and retry the metadata check. */
      } finally {
        checking = false
        if (!monitor.stopped) monitor.timer = setTimeout(check, 15000)
      }
    }
    const resume = () => {
      if (document.visibilityState === 'visible') void check()
    }
    window.addEventListener('focus', resume)
    document.addEventListener('visibilitychange', resume)
    monitor.cleanup = () => {
      window.removeEventListener('focus', resume)
      document.removeEventListener('visibilitychange', resume)
    }
    void check()
  })

  onBeforeUnmount(() => {
    stopped = true
    requestVersion++
    clearTimeout(retryTimer)
    const monitor = monitors.get(sync)
    if (!monitor || --monitor.consumers > 0) return
    monitor.stopped = true
    clearTimeout(monitor.timer)
    monitor.cleanup()
    monitors.delete(sync)
  })
}
