import { defineStore } from 'pinia'
import { getSyncProjectConfigs, postSync, postSyncAll } from '@/services/sync'
import { getHistogramProjects } from '@/services/histogram'
import type { SyncProjectConfig } from '@/services/sync'

const projectSyncPromises = new Map<number, Promise<void>>()
let syncAllPromise: ReturnType<typeof postSyncAll> | null = null
const metadataChecks = new WeakMap<object, Promise<void>>()

export const useSyncStatusStore = defineStore('syncStatus', {
  state: () => ({
    syncAllLoading: false,
    syncingProjects: {} as Record<number, boolean>,
    backendSyncingProjects: {} as Record<number, boolean>,
    dataRevision: 0,
    syncSnapshot: null as string | null,
    histogramSnapshot: null as string | null,
  }),

  getters: {
    isProjectSyncing: (state) => (projectId: number) =>
      Boolean(
        state.syncingProjects[projectId] ||
        state.backendSyncingProjects[projectId],
      ),
    activeProjectSyncs: (state) =>
      new Set([
        ...Object.keys(state.syncingProjects).filter(
          (id) => state.syncingProjects[Number(id)],
        ),
        ...Object.keys(state.backendSyncingProjects),
      ]).size,
  },

  actions: {
    updateBackendSyncStatus(configs: SyncProjectConfig[]) {
      const syncing: Record<number, boolean> = {}
      for (const config of configs) {
        const status = config.sync_status?.trim().toLowerCase()
        if (status === 'running' || status === 'in_progress') {
          syncing[config.project_id] = true
        }
      }
      // Keep local requests separate so polling cannot clear their loading state.
      this.backendSyncingProjects = syncing
    },

    refreshCharts() {
      this.dataRevision++
    },

    async checkForChanges() {
      const pending = metadataChecks.get(this)
      if (pending) return pending
      const check = (async () => {
        const [configs, histogram] = await Promise.allSettled([
          getSyncProjectConfigs(),
          getHistogramProjects(),
        ])
        let changed = false
        if (configs.status === 'fulfilled') {
          this.updateBackendSyncStatus(configs.value)
          const snapshot = JSON.stringify(
            configs.value
              .map((config) => ({
                id: config.id,
                projectId: config.project_id,
                jiraProject: config.jira_project_name,
                jiraKey: config.jira_project_key,
                lastSynced: config.last_synced,
                syncStatus: config.sync_status,
                syncFinishedAt: config.sync_finished_at,
                syncTimeOne: config.sync_time_one,
                syncTimeTwo: config.sync_time_two,
              }))
              .sort((a, b) => a.id - b.id),
          )
          changed = this.syncSnapshot !== null && snapshot !== this.syncSnapshot
          this.syncSnapshot = snapshot
        }
        if (histogram.status === 'fulfilled') {
          const snapshot = JSON.stringify(
            [...new Set(histogram.value.project_ids)].sort((a, b) => a - b),
          )
          changed ||=
            this.histogramSnapshot !== null &&
            snapshot !== this.histogramSnapshot
          this.histogramSnapshot = snapshot
        }
        if (changed) this.refreshCharts()
        if (configs.status === 'rejected' && histogram.status === 'rejected') {
          throw configs.reason
        }
      })().finally(() => {
        metadataChecks.delete(this)
      })
      metadataChecks.set(this, check)
      return check
    },

    async syncCompleted() {
      // Finish any pre-sync metadata request before checking the completed sync.
      try {
        await metadataChecks.get(this)
      } catch {
        /* Retry below. */
      }
      const revision = this.dataRevision
      try {
        await this.checkForChanges()
      } catch {
        /* A successful sync still invalidates the data. */
      }
      if (this.dataRevision === revision) this.refreshCharts()
    },

    async runSyncAll() {
      if (syncAllPromise) return syncAllPromise
      if (this.activeProjectSyncs > 0) return

      this.syncAllLoading = true
      syncAllPromise = postSyncAll()
        .then(async (result) => {
          await this.syncCompleted()
          return result
        })
        .finally(() => {
          this.syncAllLoading = false
          syncAllPromise = null
        })

      return syncAllPromise
    },

    async runProjectSync(projectId: number) {
      const existingPromise = projectSyncPromises.get(projectId)
      if (existingPromise) return existingPromise
      if (this.syncAllLoading || this.isProjectSyncing(projectId)) return

      this.syncingProjects[projectId] = true
      const syncPromise = postSync(projectId)
        .then(() => this.syncCompleted())
        .finally(() => {
          this.syncingProjects[projectId] = false
          delete this.syncingProjects[projectId]
          projectSyncPromises.delete(projectId)
        })

      projectSyncPromises.set(projectId, syncPromise)
      return syncPromise
    },
  },
})
