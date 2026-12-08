<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from '#app'
import AppShell from '~/components/AppShell.vue'
import GanttCalendarFilter from '~/components/TChartPage/GanttCalendarFilter.vue'
import GanttChart from '~/components/TChartPage/GanttChart.vue'
import GanttSearchBar from '~/components/TChartPage/GanttSearchBar.vue'
import GanttTaskFilter from '~/components/TChartPage/GanttTaskFilter.vue'
import MetricCards from '~/components/TChartPage/MetricCards.vue'
import ProjectCard from '~/components/TChartPage/ProjectCard.vue'
import { useSyncRefresh } from '~/composables/useSyncRefresh'
import { useTChartProject } from '~/composables/useTChartProject'
import { getProjectTaskList, type TaskListResponse } from '~/services/tasks'
import type { GanttTaskStatusFilter } from '~/utils/TChartPage/tMinusGantt'
import { getApiErrorMessage } from '~/utils/Universal/api-errors'

definePageMeta({
  middleware: 'auth',
})

const route = useRoute()
const tasks = ref<TaskListResponse | null>(null)
const today = ref(new Date())
const loading = ref(true)
const selectedDatesFilter = ref('days')
const selectedTaskFilter = ref<GanttTaskStatusFilter>('all')
const searchQuery = ref('')
let headerRequestVersion = 0

const {
  projects,
  project,
  goLiveDate,
  selectedProjectId,
  error,
  loadProject,
  saveGoLiveDate,
} = useTChartProject()

async function loadHeader() {
  const version = ++headerRequestVersion
  loading.value = true
  error.value = ''
  tasks.value = null
  try {
    const selected = await loadProject()
    if (version !== headerRequestVersion) return
    if (!selected) {
      error.value =
        route.query.project_id == null
          ? 'No projects are available.'
          : 'The requested project is unavailable.'
      return false
    }

    const projectId = selected.project_id
    const taskResponse = await getProjectTaskList(projectId)
    if (
      version !== headerRequestVersion ||
      project.value?.project_id !== projectId
    ) {
      return
    }
    tasks.value = taskResponse
    today.value = new Date()
    return true
  } catch (err: unknown) {
    if (version !== headerRequestVersion) return
    error.value = getApiErrorMessage(
      err,
      'Unable to load project details or tasks.',
    )
    return false
  } finally {
    if (version === headerRequestVersion) loading.value = false
  }
}

watch(
  () => route.query.project_id,
  () => {
    project.value = null
    void loadHeader()
  },
)
useSyncRefresh(loadHeader, { immediate: true })
onBeforeUnmount(() => {
  headerRequestVersion++
})
</script>

<template>
  <AppShell>
    <section
      class="project-detail"
      aria-label="T Minus project overview"
      :aria-busy="loading"
    >
      <ProjectCard
        v-model:selected-project-id="selectedProjectId"
        :go-live-date="goLiveDate"
        :projects="projects"
        :project="project"
        :loading="loading"
        :error="error"
        @update:go-live-date="saveGoLiveDate"
        @retry="loadHeader"
      />
      <MetricCards :tasks="tasks" :today="today" :loading="loading" />
      <div class="search-toolbar">
        <GanttSearchBar v-model="searchQuery" />
        <GanttTaskFilter v-model="selectedTaskFilter" />
        <GanttCalendarFilter v-model="selectedDatesFilter" />
      </div>
      <GanttChart
        :tasks="tasks?.tasks ?? []"
        :selected-project-id="selectedProjectId"
        :today="today"
        :zoom="selectedDatesFilter"
        :search-query="searchQuery"
        :task-filter="selectedTaskFilter"
        :go-live-date="goLiveDate"
        :loading="loading"
      />
    </section>
  </AppShell>
</template>

<style scoped>
.project-detail {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
  gap: 18px;
  color: #eef7ff;
}

.search-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}
</style>
