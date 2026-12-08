<script setup lang="ts">
import AssigneeProjectsChart from '~/components/HomeAllProjects/AssigneeProjectsChart.vue'
import AverageHistoryPanel from '~/components/HomeAllProjects/AverageHistoryPanel.vue'
import ProjectMetricCards from '~/components/HomeAllProjects/ProjectMetricCards.vue'
import IndividualProjectOverview from '~/components/HomeIndividualProject/IndividualProjectOverview.vue'
import { ref, computed, watch, nextTick } from 'vue'
import { useFileExport } from '~/composables/useFileExport'
import { useSyncRefresh } from '~/composables/useSyncRefresh'
import { provideProjectDialogState } from '~/composables/useProjectDialogState'
import { useSyncStatusStore } from '~/stores/sync-status'
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import AppShell from '~/components/AppShell.vue'
import UniProjectsFilter from '~/components/Universal/Uni-Projects-Filter.vue'
import OverviewExportButtons from '~/components/Universal/Uni-ExportButtons.vue'
import { getProjectOverview, type OverviewProject } from '~/services/projects'
import {
  overviewExportTXT,
  overviewExportCSV,
  overviewExportPDF,
} from '~/services/exports'

definePageMeta({
  middleware: 'auth',
})

const projects = ref<OverviewProject[]>([])
provideProjectDialogState()
const syncStatus = useSyncStatusStore()
const additionsExpanded = ref(true)
const selectedProjectId = ref<number | null>(null)
const overviewTop = ref<HTMLElement | null>(null)
async function selectHistoryProject(projectId: number) {
  selectedProjectId.value = projectId
  await nextTick()
  overviewTop.value?.focus({ preventScroll: true })
  window.scrollTo({ top: 0, behavior: 'instant' })
}
const selectedProject = computed(() =>
  projects.value.find(
    (project) => project.project_id === selectedProjectId.value,
  ),
)
const projectFilterOptions = computed(() => [
  { title: 'All projects', value: null },
  ...[
    ...new Map(
      projects.value.map((project) => [project.project_id, project]),
    ).values(),
  ]
    .sort((a, b) =>
      (a.project_name || a.jira_project_key || '').localeCompare(
        b.project_name || b.jira_project_key || '',
      ),
    )
    .map((project) => ({
      title:
        project.project_name ||
        project.jira_project_key ||
        `Project ${project.project_id}`,
      value: project.project_id,
    })),
])

const loadingCount = ref(0)
const overviewLoaded = ref(false)
const loading = computed(() => !overviewLoaded.value || loadingCount.value > 0)
const error = ref('')

const beginLoading = () => {
  loadingCount.value += 1
}

const endLoading = () => {
  loadingCount.value = Math.max(0, loadingCount.value - 1)
}

const fetchProjects = async () => {
  beginLoading()
  error.value = ''

  try {
    const res = await getProjectOverview()
    projects.value = res.configured_projects

    return true
  } catch (err: unknown) {
    error.value = getApiErrorMessage(err, 'Unable to load project overview.')
    return false
  } finally {
    overviewLoaded.value = true
    endLoading()
  }
}

watch(projects, (updatedProjects) => {
  if (
    selectedProjectId.value !== null &&
    !updatedProjects.some(
      (project) => project.project_id === selectedProjectId.value,
    )
  )
    selectedProjectId.value = null
})

useSyncRefresh(fetchProjects, { immediate: true })

const { exportLoading, runExport } = useFileExport({
  request: (type) => {
    if (type === 'csv') return overviewExportCSV()
    if (type === 'txt') return overviewExportTXT()
    return overviewExportPDF()
  },
  filename: (type) => `overview-export.${type}`,
  error,
})
</script>

<template>
  <AppShell title="Overview" subtitle="Progress across mock Jira projects.">
    <template #header-actions>
      <div class="overview-controls">
        <UniProjectsFilter
          v-model="selectedProjectId"
          :items="projectFilterOptions"
          class="project-filter"
        />
        <v-btn
          variant="outlined"
          prepend-icon="mdi-refresh"
          :loading="loading"
          @click="syncStatus.refreshCharts()"
        >
          Refresh
        </v-btn>
        <OverviewExportButtons :loading="exportLoading" @export="runExport" />
      </div>
    </template>
    <div ref="overviewTop" class="overview-top" tabindex="-1" />
    <IndividualProjectOverview
      v-if="selectedProject"
      :key="selectedProject.project_id"
      :project-id="selectedProject.project_id"
      :project-name="
        selectedProject.project_name || selectedProject.jira_project_key
      "
      :project="selectedProject"
    />
    <template v-else>
      <div class="projects-assignees-row">
        <ProjectMetricCards
          :projects="projects"
          :loading="loading"
          :error="error"
          @retry="fetchProjects"
        />
        <AssigneeProjectsChart
          :projects="projects"
          :loading="loading"
          :error="error"
          @retry="fetchProjects"
        />
      </div>

      <div class="average-history-row">
        <AverageHistoryPanel
          v-model:additions-expanded="additionsExpanded"
          metric="progress"
          :projects="projects"
          @select-project="selectHistoryProject"
        />
        <AverageHistoryPanel
          v-model:additions-expanded="additionsExpanded"
          metric="duration"
          :projects="projects"
          @select-project="selectHistoryProject"
        />
      </div>
    </template>

    <ErrorSnackbar :message="error" />
  </AppShell>
</template>

<style scoped>
.projects-assignees-row {
  --project-card-row-height: 116px;
  --project-card-gap: 12px;
  --project-cards-height: calc(
    3 * var(--project-card-row-height) + 2 * var(--project-card-gap)
  );
  display: grid;
  grid-template-columns: minmax(0, 2.5fr) minmax(300px, 1fr);
  align-items: start;
  gap: 18px;
  margin-bottom: 1.2rem;
}

.projects-assignees-row :deep(.project-progress) {
  min-width: 0;
  margin-bottom: 0;
}

@media (max-width: 1100px) {
  .projects-assignees-row {
    grid-template-columns: minmax(0, 1fr);
  }
}

.overview-controls {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 12px;
  min-width: 0;
}

.project-filter {
  flex: 0 1 280px;
  min-width: 180px;
}

.muted {
  color: rgba(255, 255, 255, 0.7);
  margin: 0;
}

.histogram-header {
  padding: 16px 16px 0;
  font-weight: 600;
  font-size: 18px;
  color: #f6fbff;
}

.multi-status-header {
  padding: 16px 16px 0;
  font-weight: 600;
  font-size: 18px;
  color: #f6fbff;
}

.histogram-header h3 {
  margin: 0;
}

.progress-container {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
}

.page-shell {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  min-height: 100vh;
  background:
    radial-gradient(
      circle at 12% 18%,
      rgba(68, 155, 214, 0.16),
      transparent 30%
    ),
    radial-gradient(
      circle at 82% 8%,
      rgba(43, 119, 181, 0.24),
      transparent 35%
    ),
    linear-gradient(135deg, #071926, #0b2740 40%, #071926 85%);
  color: #eef7ff;
}

.sidebar {
  background: linear-gradient(
    180deg,
    rgba(10, 39, 64, 0.9),
    rgba(7, 25, 42, 0.95)
  );
  border-right: 1px solid rgba(255, 255, 255, 0.06);
  padding: 1.5rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.sidebar-spacer {
  flex: 1;
}

.logo {
  font-weight: 800;
  margin-bottom: 0.6rem;
  color: #eef7ff;
}

.nav-section {
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: rgba(255, 255, 255, 0.55);
  margin-top: 0.6rem;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.55rem 0.65rem;
  border-radius: 10px;
  color: rgba(255, 255, 255, 0.82);
  text-decoration: none;
}

.nav-link.active {
  background: rgba(77, 157, 214, 0.2);
  font-weight: 700;
}

.content {
  padding: 1.5rem 2rem 2.5rem;
  min-width: 0;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1rem;
}

.muted {
  color: rgba(255, 255, 255, 0.7);
  margin: 0;
}

.refresh-btn {
  background: linear-gradient(135deg, #69b7ee, #1f6da8);
  color: #fff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}

.logout-btn {
  border-color: rgba(255, 255, 255, 0.35);
  color: #eef7ff;
}

.panel {
  background: linear-gradient(
    145deg,
    rgba(20, 82, 126, 0.7),
    rgba(8, 41, 68, 0.9)
  );
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
  color: #eef7ff;
}

.table-panel {
  padding: 0.4rem 0.25rem;
  margin-bottom: 1.2rem;
}

.chart-panel {
  padding: 1rem 1rem 0.6rem;
}

.grid-line {
  border-top: 1px dashed rgba(255, 255, 255, 0.08);
}

.history-sparkline-area {
  height: 100%;
  width: 100%;
}

.average-completion-panel {
  width: 65%;
  min-width: 0;
  box-sizing: border-box;
}

@media (max-width: 760px) {
  .average-completion-panel {
    width: 100%;
  }
}

.average-history-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: stretch;
  gap: 1.2rem;
  margin-bottom: 1.2rem;
}

@media (max-width: 1000px) {
  .average-history-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
