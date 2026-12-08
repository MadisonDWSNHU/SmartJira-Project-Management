<script setup lang="ts">
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, onMounted, ref } from 'vue'
import { useSyncRefresh } from '@/composables/useSyncRefresh'
import AppShell from '~/components/AppShell.vue'
import CreateSyncConfig from '~/components/SyncPage/CreateSyncConfig.vue'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import UniDataTable from '~/components/Universal/Uni-DataTable.vue'
import UniTablePanel from '~/components/Universal/Uni-TablePanel.vue'
import SearchBar from '~/components/Universal/Uni-SearchBar.vue'
import SyncConfigDeleteButton from '~/components/SyncPage/DeleteSyncConfig.vue'
import SyncConfigEditButton from '~/components/SyncPage/EditSyncConfig.vue'
import LinkSyncTimes from '~/components/SyncPage/LinkSyncTimes.vue'
import { useAuthStore } from '@/stores/auth'
import { useSyncStatusStore } from '@/stores/sync-status'
import {
  addHistogramProject,
  getHistogramProjects,
  removeHistogramProject,
  type TotalEstimateProjectListResponse,
} from '@/services/histogram'
import {
  getSyncProjectConfigs,
  updateProjectSyncConfig,
  type SyncProjectConfig,
} from '@/services/sync'
import { formatScheduleTime } from '@/utils/SyncPage/schedule-time'

const auth = useAuthStore()
const syncStatus = useSyncStatusStore()
const canManageConfigs = computed(() => auth.isAdmin)
const activeProjectSyncs = computed(() => syncStatus.activeProjectSyncs)

type ScheduleRow = SyncProjectConfig & {
  last_synced_display: string
  last_synced_date: string
  last_synced_time: string
  sync_time_one_display: string
  sync_time_two_display: string
  time_until_next_sync_display: string
}

type TableHeader = {
  title: string
  key: string
  sortable?: boolean
  width?: number
  align?: 'start' | 'center' | 'end'
}

const loading = ref(false)
const search = ref('')
const error = ref('')
const syncError = ref('')
const histogramError = ref('')
const histogramLoaded = ref(false)
const includeHistogram = ref<Record<string, boolean>>({})
const pendingHistogram = ref<Record<string, boolean>>({})
const bulkHistogramPending = ref(false)
const successSnackbar = ref(false)
const successMessage = ref('')
const successSnackbarTimeout = ref(2500)
const projectConfigs = ref<SyncProjectConfig[]>([])
const pendingClearSyncTime = ref<Record<number, boolean>>({})

const RETRY_ATTEMPTS = 3
const RETRY_BASE_DELAY_MS = 400

let latestFetch = 0

const sleep = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms))

const getErrorStatus = (err: unknown) => {
  if (!err || typeof err !== 'object') return undefined

  return (err as { response?: { status?: number } }).response?.status
}

const getErrorMessage = getApiErrorMessage

const shouldRetry = (err: unknown) => {
  const status = getErrorStatus(err)

  return (
    status === undefined || status === 408 || status === 429 || status >= 500
  )
}

// Retry reads only. Writes may already have succeeded when a response is lost.
const withRetries = async <T,>(read: () => Promise<T>): Promise<T> => {
  for (let attempt = 1; attempt <= RETRY_ATTEMPTS; attempt++) {
    try {
      return await read()
    } catch (err: unknown) {
      if (!shouldRetry(err) || attempt === RETRY_ATTEMPTS) {
        throw err
      }

      await sleep(RETRY_BASE_DELAY_MS * attempt)
    }
  }

  throw new Error('Retry attempts exhausted')
}

const fetchData = async () => {
  const fetchId = ++latestFetch

  loading.value = true
  error.value = ''
  histogramError.value = ''

  try {
    const [configsResult, histogramResult] = await Promise.allSettled([
      withRetries(getSyncProjectConfigs),
      withRetries(getHistogramProjects),
    ])

    // Ignore older refreshes that finish after a newer refresh.
    if (fetchId !== latestFetch) return

    if (configsResult.status === 'fulfilled') {
      if (Array.isArray(configsResult.value)) {
        projectConfigs.value = configsResult.value
      } else {
        error.value = 'Unable to load sync configurations: invalid response.'
      }
    } else {
      error.value = getErrorMessage(
        configsResult.reason,
        'Unable to load sync configurations.',
      )
    }

    if (histogramResult.status === 'fulfilled') {
      const response: TotalEstimateProjectListResponse = histogramResult.value
      const ids = response?.project_ids

      if (Array.isArray(ids)) {
        includeHistogram.value = Object.fromEntries(
          ids.map((id) => [String(id), true]),
        )
        histogramLoaded.value = true
      } else {
        histogramLoaded.value = false
        histogramError.value =
          'Unable to load histogram selections: invalid response.'
      }
    } else {
      histogramLoaded.value = false
      histogramError.value = getErrorMessage(
        histogramResult.reason,
        'Unable to load histogram selections.',
      )
    }
  } finally {
    if (fetchId === latestFetch) {
      loading.value = false
    }
  }
}

const handleConfigDeleted = () => {
  successMessage.value = 'Sync configuration deleted.'
  successSnackbarTimeout.value = 4000
  successSnackbar.value = true
  void fetchData()
}

const clearSecondSyncTime = async (row: SyncProjectConfig) => {
  const projectId = row.project_id
  if (
    !canManageConfigs.value ||
    loading.value ||
    !row.sync_time_two ||
    pendingClearSyncTime.value[projectId]
  )
    return

  if (!Number.isSafeInteger(row.id) || row.id <= 0) {
    error.value = 'Unable to locate the sync configuration.'
    return
  }

  pendingClearSyncTime.value[projectId] = true
  error.value = ''
  try {
    await updateProjectSyncConfig(row.id, undefined, undefined, true)
    projectConfigs.value = projectConfigs.value.map((config) =>
      config.project_id === projectId
        ? { ...config, sync_time_two: null }
        : config,
    )
    successMessage.value = 'Second sync time removed.'
    successSnackbarTimeout.value = 4000
    successSnackbar.value = true
    await fetchData()
  } catch (err: unknown) {
    error.value = getErrorMessage(err, 'Unable to remove the second sync time.')
  } finally {
    pendingClearSyncTime.value[projectId] = false
  }
}

const hasSyncProjectId = (row: SyncProjectConfig) =>
  Number.isSafeInteger(row.project_id) && row.project_id > 0

const runProjectSync = async (row: SyncProjectConfig) => {
  if (
    !canManageConfigs.value ||
    loading.value ||
    !hasSyncProjectId(row) ||
    syncStatus.syncAllLoading ||
    syncStatus.isProjectSyncing(row.project_id)
  )
    return

  syncError.value = ''
  try {
    await syncStatus.runProjectSync(row.project_id)
    successMessage.value = `Sync completed for ${row.jira_project_name || row.jira_project_key}.`
    successSnackbarTimeout.value = 4000
    successSnackbar.value = true
  } catch (err: unknown) {
    syncError.value = getErrorMessage(
      err,
      'Unable to sync project. Please try again.',
    )
  }
}

const runSyncAll = async () => {
  if (
    !canManageConfigs.value ||
    loading.value ||
    syncStatus.syncAllLoading ||
    activeProjectSyncs.value > 0
  )
    return

  syncError.value = ''
  try {
    const result = await syncStatus.runSyncAll()
    if (!result) return
    const errors = Object.values(result.errors)
    if (errors.length) {
      syncError.value = `${result.detail}. ${errors.join(' ')}`
      return
    }
    successMessage.value = 'Sync completed for all mock Jira projects.'
    successSnackbarTimeout.value = 4000
    successSnackbar.value = true
  } catch (err: unknown) {
    syncError.value = getErrorMessage(
      err,
      'Unable to sync all projects. Please try again.',
    )
  }
}

useSyncRefresh(fetchData)

const schedulesByProject = computed<ScheduleRow[]>(() =>
  projectConfigs.value.map((config) => {
    const lastSynced = formatScheduleTime(config.last_synced)
    return {
      ...config,
      sync_time_one_display:
        formatScheduleTime(config.sync_time_one, 'time').time || '--',
      sync_time_two_display:
        formatScheduleTime(config.sync_time_two, 'time').time || '--',
      last_synced_display: `${lastSynced.date} ${lastSynced.time}`.trim(),
      last_synced_date: lastSynced.date,
      last_synced_time: lastSynced.time,
      time_until_next_sync_display:
        formatScheduleTime(config.time_until_next_sync, 'duration').time ||
        '--',
    }
  }),
)

const filteredSchedules = computed(() => {
  const query = (search.value || '').trim().toLocaleLowerCase()
  if (!query) return schedulesByProject.value

  return schedulesByProject.value.filter((row) =>
    [row.jira_project_name, row.jira_project_key].some((name) =>
      name?.toLocaleLowerCase().includes(query),
    ),
  )
})

const tableItemsPerPage = ref(10)

const headers = computed<TableHeader[]>(() => {
  const columns: TableHeader[] = [
    { title: 'Jira Project', key: 'jira_project_name' },
    { title: 'Jira Key', key: 'jira_project_key' },
    { title: 'Last Sync', key: 'last_synced_display' },
    { title: 'Sync Times', key: 'sync_times', sortable: false },
    { title: 'Next Sync', key: 'time_until_next_sync_display' },
  ]

  return canManageConfigs.value
    ? [
        {
          title: '',
          key: 'histogram',
          sortable: false,
          align: 'center',
          width: 56,
        },
        ...columns,
        {
          title: 'Sync',
          key: 'sync',
          sortable: false,
          align: 'center',
          width: 64,
        },
        {
          title: 'Actions',
          key: 'actions',
          sortable: false,
          align: 'center',
        },
      ]
    : columns
})

// Supports table slots exposing either a raw row or an item wrapper.
const getTableRow = (item: ScheduleRow | { raw: ScheduleRow }): ScheduleRow =>
  'raw' in item ? item.raw : item

const getHistogramKey = (row: SyncProjectConfig) => String(row.project_id)

const histogramProjects = computed(() => [
  ...new Map(
    filteredSchedules.value
      .filter((row) => Boolean(row.project_id))
      .map((row) => [getHistogramKey(row), row]),
  ).values(),
])

const allHistogramSelected = computed(
  () =>
    histogramProjects.value.length > 0 &&
    histogramProjects.value.every(
      (row) => includeHistogram.value[getHistogramKey(row)],
    ),
)

const someHistogramSelected = computed(
  () =>
    !allHistogramSelected.value &&
    histogramProjects.value.some(
      (row) => includeHistogram.value[getHistogramKey(row)],
    ),
)

const histogramSelectionDisabled = computed(
  () =>
    !canManageConfigs.value ||
    loading.value ||
    !histogramLoaded.value ||
    bulkHistogramPending.value ||
    Object.values(pendingHistogram.value).some(Boolean),
)

const handleHistogramToggle = async (
  row: SyncProjectConfig,
  value: boolean,
  notify = true,
) => {
  const projectId = row.project_id
  const key = getHistogramKey(row)

  if (!canManageConfigs.value || loading.value || !histogramLoaded.value) {
    return
  }

  if (pendingHistogram.value[key]) return

  if (!projectId) {
    histogramError.value =
      'Unable to update histogram: missing Jira project ID.'
    return
  }

  const previousValue = includeHistogram.value[key] || false

  pendingHistogram.value[key] = true
  includeHistogram.value[key] = value
  if (notify) histogramError.value = ''

  try {
    if (value) {
      await addHistogramProject(projectId)
    } else {
      await removeHistogramProject(projectId)
    }

    if (notify) {
      const jiraName = row.jira_project_name || row.jira_project_key

      successMessage.value = value
        ? `Added ${jiraName} to histogram.`
        : `Removed ${jiraName} from histogram.`

      successSnackbarTimeout.value = 2500
      successSnackbar.value = true
    }
    return true
  } catch (err: unknown) {
    includeHistogram.value[key] = previousValue

    histogramError.value = getErrorMessage(
      err,
      value
        ? 'Unable to add histogram entry.'
        : 'Unable to remove histogram entry.',
    )
    return false
  } finally {
    pendingHistogram.value[key] = false
  }
}

const handleHistogramSelectAll = async (value: boolean) => {
  if (histogramSelectionDisabled.value) return

  const targets = histogramProjects.value.filter(
    (row) => Boolean(includeHistogram.value[getHistogramKey(row)]) !== value,
  )
  if (!targets.length) return

  bulkHistogramPending.value = true
  histogramError.value = ''
  successSnackbar.value = false
  let updated = 0

  try {
    for (const row of targets) {
      if (await handleHistogramToggle(row, value, false)) updated++
    }

    if (updated) {
      successMessage.value = `${value ? 'Added' : 'Removed'} ${updated} project${updated === 1 ? '' : 's'} ${value ? 'to' : 'from'} histogram.`
      successSnackbarTimeout.value = 4000
      successSnackbar.value = true
    }
    if (updated < targets.length) {
      histogramError.value = `Unable to update ${targets.length - updated} project(s). Please try again.`
    }
  } finally {
    bulkHistogramPending.value = false
  }
}

const getHistogramTooltip = (row: SyncProjectConfig) => {
  if (!histogramLoaded.value) {
    return 'Histogram selections are unavailable. Refresh to retry.'
  }

  return includeHistogram.value[getHistogramKey(row)]
    ? 'Remove project from histogram data?'
    : 'Include in overview histogram data?'
}

onMounted(() => {
  void fetchData()
})
</script>

<template>
  <AppShell
    title="Sync Configs"
    subtitle="View and manage sync schedules for mock Jira projects."
  >
    <ErrorSnackbar :message="error" />
    <ErrorSnackbar :message="syncError" />
    <ErrorSnackbar :message="histogramError" />

    <UniTablePanel>
      <div class="config-toolbar">
        <SearchBar v-model="search" label="Search projects" />
        <div class="config-actions">
          <CreateSyncConfig v-if="canManageConfigs" @updated="fetchData" />
          <v-btn
            class="refresh-btn"
            variant="outlined"
            prepend-icon="mdi-refresh"
            :loading="loading"
            :disabled="
              bulkHistogramPending ||
              Object.values(pendingHistogram).some(Boolean)
            "
            @click="fetchData"
          >
            Refresh
          </v-btn>
        </div>
      </div>

      <UniDataTable
        :headers="headers"
        :items="filteredSchedules"
        item-value="id"
        :loading="loading"
        loading-label="Loading sync configurations"
        fixed-header
        v-model:items-per-page="tableItemsPerPage"
        class="sync-table"
        aria-label="Project sync schedules"
        :class="{ 'has-histogram': canManageConfigs }"
        :sort-by="[{ key: 'jira_project_name', order: 'asc' }]"
      >
        <template #header.sync_times>
          <div class="sync-times-heading">
            <span>Sync Times</span>
            <LinkSyncTimes
              v-if="canManageConfigs"
              :disabled="loading || !projectConfigs.length"
              @updated="fetchData"
            />
          </div>
        </template>

        <template #item.last_synced_display="{ item }">
          <div class="last-sync">
            <span>{{ getTableRow(item).last_synced_date }}</span>
            <span
              v-if="getTableRow(item).last_synced_time"
              class="last-sync-time"
            >
              {{ getTableRow(item).last_synced_time }}
            </span>
          </div>
        </template>

        <template #item.sync_times="{ item }">
          <div class="sync-times">
            <span
              v-for="(time, index) in [
                getTableRow(item).sync_time_one_display,
                getTableRow(item).sync_time_two_display,
              ]"
              :key="index"
              :class="[
                time === '--' ? 'empty-time' : 'time-badge',
                {
                  'removable-time':
                    index === 1 && time !== '--' && canManageConfigs,
                },
              ]"
            >
              {{ time === '--' ? '—' : time }}
              <UniTooltip
                v-if="index === 1 && time !== '--' && canManageConfigs"
                text="Remove second sync time"
              >
                <template #activator="{ props: tooltipProps }">
                  <button
                    v-bind="tooltipProps"
                    type="button"
                    class="clear-sync-time"
                    aria-label="Remove second sync time"
                    :disabled="
                      loading ||
                      pendingClearSyncTime[getTableRow(item).project_id]
                    "
                    :aria-busy="
                      Boolean(
                        pendingClearSyncTime[getTableRow(item).project_id],
                      )
                    "
                    @click.stop="clearSecondSyncTime(getTableRow(item))"
                  >
                    <v-icon icon="mdi-close" size="16" aria-hidden="true" />
                  </button>
                </template>
              </UniTooltip>
            </span>
          </div>
        </template>

        <template #item.time_until_next_sync_display="{ item }">
          <span
            class="next-sync-badge"
            :class="{
              'is-scheduled':
                getTableRow(item).time_until_next_sync_display !== '--',
            }"
          >
            {{
              getTableRow(item).time_until_next_sync_display === '--'
                ? 'Not scheduled'
                : getTableRow(item).time_until_next_sync_display
            }}
          </span>
        </template>

        <template #no-data>
          <div class="empty-state">
            {{
              search
                ? 'No projects match your search.'
                : 'No sync configurations available.'
            }}
          </div>
        </template>

        <template v-if="canManageConfigs" #header.histogram>
          <div class="histogram-cell">
            <v-checkbox-btn
              class="histogram-checkbox"
              aria-label="Include all filtered projects in histogram"
              :model-value="allHistogramSelected"
              :indeterminate="someHistogramSelected"
              :disabled="
                histogramSelectionDisabled || !histogramProjects.length
              "
              @click.stop
              @update:model-value="handleHistogramSelectAll(Boolean($event))"
            />
          </div>
        </template>

        <template v-if="canManageConfigs" #item.histogram="{ item }">
          <div class="histogram-cell">
            <UniTooltip
              :text="getHistogramTooltip(getTableRow(item))"
              location="top"
            >
              <template #activator="{ props }">
                <v-checkbox-btn
                  v-bind="props"
                  class="histogram-checkbox"
                  :aria-label="getHistogramTooltip(getTableRow(item))"
                  :model-value="
                    includeHistogram[getHistogramKey(getTableRow(item))] ||
                    false
                  "
                  :indeterminate="
                    pendingHistogram[getHistogramKey(getTableRow(item))] ||
                    false
                  "
                  :disabled="
                    loading ||
                    !histogramLoaded ||
                    bulkHistogramPending ||
                    pendingHistogram[getHistogramKey(getTableRow(item))] ||
                    false
                  "
                  @click.stop
                  @update:model-value="
                    handleHistogramToggle(getTableRow(item), Boolean($event))
                  "
                />
              </template>
            </UniTooltip>
          </div>
        </template>

        <template v-if="canManageConfigs" #header.sync>
          <UniTooltip text="Sync all projects">
            <template #activator="{ props: tooltipProps }">
              <v-btn
                v-bind="tooltipProps"
                icon
                size="small"
                variant="text"
                class="sync-all-button"
                aria-label="Sync all projects"
                :loading="syncStatus.syncAllLoading"
                :disabled="
                  loading || syncStatus.syncAllLoading || activeProjectSyncs > 0
                "
                @click.stop="runSyncAll"
              >
                <v-icon icon="mdi-sync" size="30" />
              </v-btn>
            </template>
          </UniTooltip>
        </template>

        <template v-if="canManageConfigs" #item.sync="{ item }">
          <UniTooltip text="Sync project">
            <template #activator="{ props: tooltipProps }">
              <v-btn
                v-bind="tooltipProps"
                icon
                size="small"
                variant="text"
                class="sync-button"
                :aria-label="`Sync ${getTableRow(item).jira_project_name || getTableRow(item).jira_project_key}`"
                :loading="
                  syncStatus.syncAllLoading ||
                  syncStatus.isProjectSyncing(getTableRow(item).project_id)
                "
                :disabled="
                  loading ||
                  syncStatus.syncAllLoading ||
                  syncStatus.isProjectSyncing(getTableRow(item).project_id) ||
                  !hasSyncProjectId(getTableRow(item))
                "
                @click.stop="runProjectSync(getTableRow(item))"
              >
                <v-icon icon="mdi-sync" size="30" />
              </v-btn>
            </template>
          </UniTooltip>
        </template>

        <template v-if="canManageConfigs" #item.actions="{ item }">
          <div class="row-actions">
            <SyncConfigEditButton
              :row="getTableRow(item)"
              @updated="fetchData"
            />

            <SyncConfigDeleteButton
              :row="getTableRow(item)"
              @deleted="handleConfigDeleted"
            />
          </div>
        </template>
      </UniDataTable>
    </UniTablePanel>

    <UniSnackbar
      v-model="successSnackbar"
      :timeout="successSnackbarTimeout"
      type="success"
    >
      {{ successMessage }}
    </UniSnackbar>
  </AppShell>
</template>

<style scoped>
.sync-times-heading {
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}
.sync-table {
  --data-table-header-height: 64px;
  --data-table-row-height: 85px;
  --data-table-min-width: 820px;
}

.sync-table :deep(.v-table__wrapper) {
  /* Eight data rows plus the header; the footer sits outside this scroll area. */
  max-height: calc(
    var(--data-table-header-height) + 8 * var(--data-table-row-height)
  );
  overflow: auto;
}

.config-toolbar,
.config-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.config-toolbar {
  margin-bottom: 0.6rem;
}

.config-actions {
  justify-content: flex-end;
  margin-inline-start: auto;
}

.refresh-btn {
  min-height: 44px;
}

.last-sync {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  white-space: nowrap;
}

.sync-times {
  display: flex;
  flex-direction: row;
  align-items: center;
  flex-wrap: nowrap;
  gap: 8px;
  white-space: nowrap;
}

.last-sync-time,
.empty-time {
  color: #a8c2d8;
}

.time-badge {
  position: relative;
  padding: 10px 8px;
  border: 1px solid rgba(76, 162, 235, 0.65);
  border-radius: 7px;
  background: linear-gradient(
    135deg,
    rgba(32, 109, 171, 0.5),
    rgba(25, 72, 119, 0.55)
  );
  color: #91dff5;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.removable-time {
  padding-right: 30px;
}

.clear-sync-time {
  position: absolute;
  top: 1px;
  right: 1px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  padding: 0;
  appearance: none;
  background: transparent;
  border: none;
  box-shadow: none;
  color: #ff6b6b;
  cursor: pointer;
}

.clear-sync-time:hover:not(:disabled) {
  color: #ff3333;
}

.clear-sync-time:focus-visible {
  outline: 2px solid #ff6b6b;
  outline-offset: 2px;
}

.clear-sync-time:disabled {
  opacity: 0.5;
  cursor: wait;
}

.next-sync-badge {
  display: inline-block;
  padding: 10px 10px;
  border-radius: 9px;
  border: 1px solid rgba(106, 151, 188, 0.22);
  background: rgba(63, 100, 132, 0.2);
  color: #c1d3e3;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.next-sync-badge.is-scheduled {
  background: rgba(32, 125, 105, 0.2);
  border-color: rgba(78, 186, 148, 0.35);
  color: #88dfbe;
  font-weight: 600;
}

.empty-state {
  padding: 32px 16px;
  color: #b9d0e3;
}

.row-actions {
  display: flex;
  justify-content: center;
  gap: 0.5rem;
}

.sync-button {
  color: #69b7ee;
}

.sync-all-button {
  background: var(--smart-btn-background);
  color: #fff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
}

.sync-table.has-histogram :deep(th:first-child),
.sync-table.has-histogram :deep(td:first-child) {
  border-right: 1px solid rgba(75, 139, 184, 0.32);
}

.histogram-cell {
  display: flex;
  align-items: center;
  justify-content: center;
}

.histogram-checkbox {
  flex: 0 0 auto;
}

.histogram-tooltip {
  font-size: 0.9rem;
  padding: 0.5rem 0.75rem;
  max-width: 220px;
  text-align: center;
}
</style>
