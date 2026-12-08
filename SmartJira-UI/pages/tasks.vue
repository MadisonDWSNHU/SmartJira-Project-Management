<script setup lang="ts">
import { useFileExport, type ExportType } from '~/composables/useFileExport'
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from '#app'
import AppShell from '~/components/AppShell.vue'
import UniDataTable from '~/components/Universal/Uni-DataTable.vue'
import UniTablePanel from '~/components/Universal/Uni-TablePanel.vue'
import UniProjectsFilter from '~/components/Universal/Uni-Projects-Filter.vue'
import OverviewExportButtons from '~/components/Universal/Uni-ExportButtons.vue'
import SearchBar from '~/components/Universal/Uni-SearchBar.vue'
import ToggleExpandButton from '~/components/Universal/Uni-Toggle-Expand-Button.vue'
import TotalTasksDisplay from '~/components/TasksPage/TotalTasksDisplay.vue'
import { getSyncProjectConfigs, type SyncProjectConfig } from '@/services/sync'
import { getTasksForProject, type TaskItem } from '@/services/tasks'
import {
  findTaskStatusMeta,
  getTaskStatusMeta,
} from '@/utils/TasksPage/taskStatus'
import {
  taskIdsFromQuery,
  isHighlightedTask,
  taskSelectionKey,
} from '@/utils/TasksPage/taskHighlights'
import { taskExportCSV, taskExportPDF, taskExportTXT } from '@/services/exports'

const projects = ref<SyncProjectConfig[]>([])

const selectedProject = ref<number | null | undefined>(null)
const route = useRoute()
const linkedProjectId = computed(() => {
  const value = route.query.project_id
  const id = Number(Array.isArray(value) ? value[0] : value)
  return Number.isSafeInteger(id) && id > 0 ? id : null
})
const tasks = ref<TaskItem[]>([])
const collapsed = ref<Set<string>>(new Set())
const loading = ref(true)
const error = ref('')
const RETRY_ATTEMPTS = 3
const RETRY_BASE_DELAY_MS = 400

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

const getErrorStatus = (err: unknown) => {
  if (!err || typeof err !== 'object') return undefined
  const response = (err as { response?: { status?: number } }).response
  return response?.status
}

const getErrorMessage = getApiErrorMessage

const shouldRetry = (err: unknown) => {
  const status = getErrorStatus(err)
  if (!status) return true
  if (status === 408 || status === 429) return true
  return status >= 500
}

const withRetries = async <T,>(fn: () => Promise<T>) => {
  for (let attempt = 1; attempt <= RETRY_ATTEMPTS; attempt++) {
    try {
      return await fn()
    } catch (err) {
      if (!shouldRetry(err) || attempt === RETRY_ATTEMPTS) throw err
      const delay = RETRY_BASE_DELAY_MS * attempt
      await sleep(delay)
    }
  }
  throw new Error('Retry attempts exhausted')
}

const headers = [
  { title: 'Priority', key: 'task_priority' },
  { title: 'Task Name', key: 'task_name' },
  { title: 'Status', key: 'task_status' },
  { title: 'Progress', key: 'progress_display' },
  { title: 'Last %', key: 'last_progress_display' },
  { title: 'Since Sync', key: 'progress_change_display' },
]

const totalTasks = computed(() => tasks.value.length)
const search = ref('')
const showOnlyHighlighted = ref(true)
const selectedTaskKey = computed(() => {
  if (selectedProject.value !== linkedProjectId.value) return null
  const value = route.query.selected_task
  return typeof value === 'string' && /^task:[1-9]\d*$/.test(value)
    ? value
    : null
})
const addedTaskIds = computed(() =>
  selectedProject.value === linkedProjectId.value
    ? taskIdsFromQuery(route.query.added_task_ids)
    : new Set<string>(),
)
const hasAddedTaskFilter = computed(() => addedTaskIds.value.size > 0)
const isAddedTask = (task: TaskItem) =>
  isHighlightedTask(task, addedTaskIds.value)
const matchingAddedCount = computed(
  () => tasks.value.filter(isAddedTask).length,
)
const highlightedStatus = computed(() => {
  if (selectedProject.value !== linkedProjectId.value) return null
  const status = route.query.highlight_status
  return status === 'in_progress' || status === 'open' || status === 'blocked'
    ? status
    : null
})
const isStatusHighlightedTask = (task: TaskItem) =>
  highlightedStatus.value !== null &&
  !task.has_children &&
  task.task_status === highlightedStatus.value
const matchingStatusCount = computed(
  () => tasks.value.filter(isStatusHighlightedTask).length,
)
const hasTaskHighlight = computed(
  () =>
    selectedTaskKey.value !== null ||
    hasAddedTaskFilter.value ||
    highlightedStatus.value !== null,
)
type SelectableTask = TaskItem & { selectionKey?: string | null }
const isSelectedTask = (task: SelectableTask) =>
  selectedTaskKey.value !== null
    ? (task.selectionKey !== undefined
        ? task.selectionKey
        : taskSelectionKey(task)) === selectedTaskKey.value
    : isAddedTask(task) || isStatusHighlightedTask(task)
const matchingSelectedCount = computed(
  () => tasks.value.filter(isSelectedTask).length,
)
const taskRowProps = ({ item }: { item: SelectableTask }) => ({
  class: isSelectedTask(item) ? 'new-task-row' : undefined,
})

const getTaskId = (task: TaskItem) => task.task_id ?? ''

const getTaskName = (task: TaskItem) => task.task_name ?? ''

const getTaskStatus = (task: TaskItem) => task.task_status ?? ''

const getTaskPriority = (task: TaskItem) => task.task_priority ?? ''

const formattedTasks = computed(() =>
  tasks.value.map((t) => {
    const status = getTaskStatus(t)

    return {
      ...t,
      selectionKey: taskSelectionKey(t),
      id: getTaskId(t),
      task_name: getTaskName(t),
      task_priority: getTaskPriority(t),
      progress_display: formatPercent(t.progress, status),
      last_progress_display: formatPercent(t.last_progress, status),
      progress_change_display: formatDelta(t.progress_change),
    }
  }),
)

const visibleTasks = computed(() => {
  const term = search.value.trim().toLowerCase()
  const source =
    hasTaskHighlight.value && showOnlyHighlighted.value
      ? formattedTasks.value.filter(isSelectedTask)
      : formattedTasks.value
  const base =
    term || (hasTaskHighlight.value && showOnlyHighlighted.value)
      ? source
      : source.filter((item) => {
          if (!item.path) return true
          const segments = item.path.split('.')
          let prefix = ''

          for (let i = 0; i < segments.length - 1; i++) {
            const segment = segments[i]
            if (segment === undefined) continue

            prefix = prefix ? `${prefix}.${segment}` : segment

            if (collapsed.value.has(prefix)) return false
          }
          return true
        })

  if (!term) return base
  return base.filter(
    (item) =>
      getTaskName(item).toLowerCase().includes(term) ||
      getTaskPriority(item).toLowerCase().includes(term) ||
      getTaskStatus(item).toLowerCase().includes(term) ||
      (findTaskStatusMeta(item.task_status)?.label ?? '')
        .toLowerCase()
        .includes(term) ||
      (item.path || '').toLowerCase().includes(term),
  )
})

const tableItemsPerPage = computed(() =>
  Math.max(15, visibleTasks.value.length),
)

const fetchProjects = async () => {
  try {
    const res = await withRetries(() => getSyncProjectConfigs())
    projects.value = Array.isArray(res) ? res : []
    if (!projects.value.length) {
      loading.value = false
    }
    const firstProject = projects.value[0]
    if (linkedProjectId.value !== null) {
      const project = projects.value.find(
        (item) => item.project_id === linkedProjectId.value,
      )
      if (!project) {
        error.value = 'The requested project is no longer available.'
        loading.value = false
        return
      }
      selectedProject.value = project.project_id
    } else if (selectedProject.value === null && firstProject) {
      selectedProject.value = firstProject.project_id
    }
  } catch (err: unknown) {
    error.value = getErrorMessage(err, 'Unable to load projects.')
    loading.value = false
  }
}

let taskRequestSequence = 0

const fetchTasks = async () => {
  const requestSequence = ++taskRequestSequence
  const projectId = selectedProject.value

  const isCurrentRequest = () =>
    requestSequence === taskRequestSequence &&
    projectId === selectedProject.value

  tasks.value = []
  collapsed.value = new Set()
  error.value = ''

  if (projectId === null || projectId === undefined) {
    loading.value = false
    return
  }

  loading.value = true

  try {
    const res = await withRetries(() => getTasksForProject(projectId))

    if (!isCurrentRequest()) return

    tasks.value = res
  } catch (err: unknown) {
    if (!isCurrentRequest()) return

    error.value = getErrorMessage(err, 'Unable to load tasks.')
  } finally {
    if (isCurrentRequest()) {
      loading.value = false
    }
  }
}

watch(
  selectedProject,
  () => {
    void fetchTasks()
  },
  { flush: 'sync' },
)

watch(linkedProjectId, (projectId) => {
  if (
    projectId !== null &&
    projects.value.some((project) => project.project_id === projectId)
  ) {
    selectedProject.value = projectId
  }
})

watch(
  [
    () => route.query.added_task_ids,
    () => route.query.selected_task,
    () => route.query.highlight_status,
    linkedProjectId,
  ],
  () => {
    showOnlyHighlighted.value = true
    search.value = ''
    collapsed.value = new Set()
  },
)

onBeforeUnmount(() => {
  ++taskRequestSequence
})

onMounted(() => {
  fetchProjects()
})

const formatPercent = (value?: number | null, task_status?: string | null) => {
  if (task_status === 'cancelled') return '-'
  if (value === null || value === undefined) return '0%'
  return `${Math.round(value)}%`
}

const formatDelta = (value?: number | null) => {
  if (value === null || value === undefined) return '0%'
  const sign = value > 0 ? '+' : ''
  return `${sign}${Math.round(value)}%`
}

const toggleRow = (item: TaskItem) => {
  if (!item.path) return
  const next = new Set(collapsed.value)
  if (next.has(item.path)) {
    next.delete(item.path)
  } else {
    next.add(item.path)
  }
  collapsed.value = next
}

const isCollapsed = (item: TaskItem) =>
  item.path ? collapsed.value.has(item.path) : false

const getParentPaths = () =>
  (tasks.value || [])
    .filter((t) => t.has_children && t.path)
    .map((t) => t.path as string)

const expandAll = () => {
  collapsed.value = new Set()
}

const collapseAll = () => {
  collapsed.value = new Set(getParentPaths())
}

const parentPaths = computed(() => getParentPaths())
const hasCollapsible = computed(() => parentPaths.value.length > 0)
const anyCollapsed = computed(() =>
  parentPaths.value.some((path) => collapsed.value.has(path)),
)

const toggleAll = () => {
  if (anyCollapsed.value) {
    expandAll()
  } else {
    collapseAll()
  }
}

const priorityMeta = (priority?: string | null) => {
  const p = (priority || '').trim().toLowerCase()
  if (p === 'highest')
    return { icon: 'mdi-chevron-double-up', color: '#ff6b6b' }
  if (p === 'high') return { icon: 'mdi-chevron-up', color: '#ff9800' }
  if (p === 'medium') return { icon: 'mdi-equal', color: '#facc15' }
  if (p === 'low') return { icon: 'mdi-chevron-down', color: '#a5d6a7' }
  if (p === 'lowest')
    return { icon: 'mdi-chevron-double-down', color: '#388e3c' }
  return { icon: 'mdi-equal', color: '#b9d0e3' }
}

const unwrapItem = <T,>(item: unknown) => {
  if (item && typeof item === 'object' && 'raw' in item) {
    return (item as { raw: T }).raw
  }
  return item as T
}

const unwrapTaskItem = (item: unknown): TaskItem => unwrapItem<TaskItem>(item)

const getTaskExportPayload = async (type: ExportType) => {
  const projectId = selectedProject.value
  if (!projectId) return null
  if (type === 'csv') return taskExportCSV(projectId)
  if (type === 'txt') return taskExportTXT(projectId)
  return taskExportPDF(projectId)
}

const { exportLoading, runExport } = useFileExport({
  request: getTaskExportPayload,
  filename: (type) => `tasks-export.${type}`,
  error,
  validate: () =>
    selectedProject.value ? undefined : 'Select a project before exporting.',
})
</script>

<template>
  <AppShell title="Tasks" subtitle="View tasks per Jira project.">
    <template #header-actions>
      <div class="tasks-header-actions">
        <UniProjectsFilter
          v-model="selectedProject"
          label="Select a Jira Project"
          theme="dark"
          :items="
            projects.map((p) => ({
              title: p.jira_project_name || p.jira_project_key,
              value: p.project_id,
            }))
          "
        />
      </div>
    </template>

    <UniTablePanel>
      <div v-if="selectedTaskKey" class="added-tasks-notice" role="status">
        <v-icon icon="mdi-format-list-bulleted" size="22" aria-hidden="true" />
        <span v-if="loading">Loading selected task…</span>
        <span v-else-if="matchingSelectedCount">
          Selected task {{ showOnlyHighlighted ? 'shown' : 'highlighted' }}.
        </span>
        <span v-else
          >The selected task is no longer available in this project.</span
        >
        <v-btn
          variant="text"
          size="small"
          @click="showOnlyHighlighted = !showOnlyHighlighted"
        >
          {{
            showOnlyHighlighted ? 'Show all tasks' : 'Show selected task only'
          }}
        </v-btn>
      </div>
      <div
        v-else-if="hasAddedTaskFilter"
        class="added-tasks-notice"
        role="status"
      >
        <v-icon icon="mdi-playlist-plus" size="22" aria-hidden="true" />
        <span v-if="loading">Loading added tasks…</span>
        <span v-else-if="matchingAddedCount">
          {{ matchingAddedCount }} added
          {{ matchingAddedCount === 1 ? 'task' : 'tasks' }}
          {{ showOnlyHighlighted ? 'shown' : 'highlighted' }}.
        </span>
        <span v-else
          >The added tasks are no longer available in this project.</span
        >
        <v-btn
          variant="text"
          size="small"
          @click="showOnlyHighlighted = !showOnlyHighlighted"
        >
          {{ showOnlyHighlighted ? 'Show all tasks' : 'Show added tasks only' }}
        </v-btn>
      </div>
      <div
        v-else-if="highlightedStatus"
        class="added-tasks-notice"
        role="status"
      >
        <v-icon icon="mdi-format-list-bulleted" size="22" aria-hidden="true" />
        <span v-if="loading">Loading tasks…</span>
        <span v-else>
          {{ matchingStatusCount }}
          {{ getTaskStatusMeta(highlightedStatus).label.toLowerCase() }}
          {{ matchingStatusCount === 1 ? 'task' : 'tasks' }}
          {{ showOnlyHighlighted ? 'shown' : 'highlighted' }}.
        </span>
        <v-btn
          variant="text"
          size="small"
          @click="showOnlyHighlighted = !showOnlyHighlighted"
        >
          {{
            showOnlyHighlighted
              ? 'Show all tasks'
              : 'Show highlighted tasks only'
          }}
        </v-btn>
      </div>
      <div class="table-heading">
        <div class="table-heading-left">
          <TotalTasksDisplay :value="totalTasks" />
          <v-btn
            size="small"
            variant="tonal"
            class="toggle-all-btn"
            :disabled="!hasCollapsible"
            @click="toggleAll"
          >
            {{ anyCollapsed ? 'Expand all' : 'Collapse all' }}
          </v-btn>
        </div>
        <div class="table-heading-spacer"></div>
        <OverviewExportButtons :loading="exportLoading" @export="runExport" />
        <SearchBar v-model="search" label="Search tasks" />
      </div>

      <div class="table-scroll">
        <UniDataTable
          :headers="headers"
          :items="visibleTasks"
          :loading="loading"
          loading-label="Loading tasks"
          :items-per-page="tableItemsPerPage"
          :row-props="taskRowProps"
          class="tasks-table"
        >
          <template #item.task_priority="{ item }">
            <div
              v-if="unwrapTaskItem(item).task_priority"
              class="pill priority-pill"
            >
              <v-icon
                :icon="priorityMeta(unwrapTaskItem(item).task_priority).icon"
                size="18"
                class="priority-icon"
                :style="{
                  color: priorityMeta(unwrapTaskItem(item).task_priority).color,
                }"
              />
              <span class="priority-text">{{
                unwrapTaskItem(item).task_priority || '--'
              }}</span>
            </div>
            <span v-else class="empty-cell"></span>
          </template>
          <template #item.task_name="{ item }">
            <div
              class="name-cell"
              :style="{
                paddingLeft: `${(unwrapTaskItem(item).indent_level || 0) * 18}px`,
              }"
            >
              <span class="task-path">{{ unwrapTaskItem(item).path }}</span>
              <ToggleExpandButton
                v-if="unwrapTaskItem(item).has_children"
                :collapsed="isCollapsed(unwrapTaskItem(item))"
                @click="toggleRow(unwrapTaskItem(item))"
              />
              <span
                class="task-name"
                :class="{ epic: unwrapTaskItem(item).has_children }"
              >
                {{ unwrapTaskItem(item).task_name || '--' }}
              </span>
              <span
                v-if="isAddedTask(unwrapTaskItem(item))"
                class="new-task-badge"
                >New</span
              >
            </div>
          </template>
          <template #item.task_status="{ item }">
            <div
              v-if="unwrapTaskItem(item).task_status"
              class="pill status-pill"
              :style="{
                color: findTaskStatusMeta(unwrapTaskItem(item).task_status)
                  ?.color,
              }"
            >
              <span class="dot" aria-hidden="true"></span>
              <span>{{
                findTaskStatusMeta(unwrapTaskItem(item).task_status)?.label ||
                '--'
              }}</span>
            </div>
            <span v-else class="empty-cell"></span>
          </template>
        </UniDataTable>
      </div>
    </UniTablePanel>

    <ErrorSnackbar :message="error" />
  </AppShell>
</template>

<style scoped>
.added-tasks-notice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  margin-bottom: 12px;
  border: 1px solid rgba(82, 223, 197, 0.3);
  border-radius: 8px;
  background: rgba(82, 223, 197, 0.08);
  color: #a7f3de;
  font-size: 0.875rem;
}

.added-tasks-notice .v-btn {
  margin-left: auto;
}

.tasks-table :deep(tbody > tr.new-task-row:nth-child(n) > td) {
  background: rgba(27, 185, 159, 0.18);
}

.tasks-table :deep(.new-task-row > td:first-child) {
  box-shadow: inset 3px 0 #52dfc5;
}

.new-task-badge {
  flex-shrink: 0;
  padding: 2px 6px;
  border-radius: 4px;
  background: rgba(82, 223, 197, 0.15);
  color: #8df2d7;
  font-size: 0.6875rem;
  font-weight: 700;
}

.table-scroll {
  --table-visible-rows: 16;
  --data-table-row-height: 44px;
  --data-table-header-height: 54px;
  --data-table-min-width: 1000px;
  --data-table-footer-padding: 0.35rem 0.5rem;
}

.tasks-table :deep(.v-table__wrapper) {
  overflow-x: auto;
  overflow-y: hidden;
}

.tasks-table :deep(table) {
  --task-columns: minmax(140px, 1fr) minmax(360px, 5fr) minmax(140px, 1.2fr)
    repeat(3, minmax(120px, 1fr));
  display: block;
}

.tasks-table :deep(thead),
.tasks-table :deep(tbody) {
  display: block;
  scrollbar-gutter: stable;
}

.tasks-table :deep(thead) {
  overflow-y: hidden;
}

.tasks-table :deep(tbody) {
  max-height: calc(var(--table-visible-rows) * var(--data-table-row-height));
  overflow-y: auto;
  overflow-x: hidden;
}

.tasks-table :deep(thead > tr),
.tasks-table :deep(tbody > tr) {
  display: grid;
  grid-template-columns: var(--task-columns);
}

.tasks-table :deep(.v-data-table__th),
.tasks-table :deep(td) {
  display: flex;
  align-items: center;
  min-width: 0;
}

.tasks-table :deep([colspan]:not([colspan='1'])) {
  grid-column: 1 / -1;
  justify-content: center;
}

.tasks-table :deep(thead::-webkit-scrollbar),
.tasks-table :deep(tbody::-webkit-scrollbar) {
  width: 10px;
}

.tasks-table :deep(tbody::-webkit-scrollbar-thumb) {
  background: #4c7194;
  border: 2px solid #0a2943;
  border-radius: 8px;
}

.tasks-table :deep(tbody::-webkit-scrollbar-button) {
  display: none;
}

.table-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.6rem;
  flex-wrap: wrap;
  gap: 12px;
}

.table-heading-left {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
}

.table-heading-spacer {
  flex: 1;
}

.table-heading :deep(.export-actions) {
  margin-right: 0.4rem;
}

.expand-all-btn {
  min-height: 28px;
  text-transform: none;
  font-weight: 600;
  color: #eef7ff;
  border: 1px solid rgba(116, 181, 229, 0.45);
  background: rgba(116, 181, 229, 0.16);
  border-radius: 8px;
  padding: 0 0.6rem;
  gap: 0.3rem;
}

.expand-all-btn :deep(.v-icon) {
  color: #eef7ff;
}

.expand-all-btn:disabled {
  opacity: 0.5;
}

.tasks-header-actions {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.priority.high {
  color: #ff6b6b;
}

.priority.medium {
  color: #ffb74d;
}

.priority.low {
  color: #8bc34a;
}

.pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.2rem 0.5rem;
  border-radius: 10px;
  font-weight: 500;
  background: rgba(63, 100, 132, 0.2);
  border: 1px solid rgba(106, 151, 188, 0.22);
  color: #e1edf7;
}

.status-pill .dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
  background: currentColor;
}

.priority-icon {
  opacity: 0.9;
}

.priority-text {
  color: #e1edf7;
}

.empty-cell {
  display: inline-block;
  min-height: 24px;
}

.name-cell {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}

.task-name {
  color: #e1edf7;
}

.task-name.epic {
  font-weight: 700;
}

.task-path {
  display: inline-block;
  font-weight: 700;
  color: #91dff5;
  min-width: 2.5rem;
  margin-right: 0.25rem;
}

.toggle-all-btn {
  text-transform: none;
  font-weight: 700;
  font-size: 0.95rem;
  padding: 0.35rem 0.75rem;
  color: #91dff5;
  background: rgba(32, 109, 171, 0.25);
  border: 1px solid rgba(76, 162, 235, 0.65);
}

.tasks-header-actions :deep(.project-select) {
  color: #d6e8f6;
}

.tasks-header-actions :deep(.v-field) {
  border-radius: 10px;
  background: rgba(8, 35, 59, 0.55);
}

.tasks-header-actions :deep(.v-field__outline) {
  color: #74a2c6;
}

.name-cell :deep(.toggle),
.name-cell :deep(.toggle-icon) {
  color: #91dff5;
}
</style>
