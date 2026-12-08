<script setup lang="ts">
import HistorySparkline from '~/components/HomePage/HistorySparkline.vue'
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed } from 'vue'
import {
  getProjectHistoryAverages,
  getProjectDurationAverages,
  type OverviewProject,
} from '~/services/projects'
import { overallChartData } from '~/utils/Projects/overallHistory'
import HistoryAdditions from '~/components/HomeAllProjects/HistoryAdditions.vue'
import { useProjectHistory } from '~/composables/useProjectHistory'

const additionsExpanded = defineModel<boolean>('additionsExpanded', {
  default: true,
})
const emit = defineEmits<{
  (event: 'select-project', projectId: number): void
}>()

const props = withDefaults(
  defineProps<{
    metric: 'progress' | 'duration'
    projects?: OverviewProject[]
  }>(),
  { projects: () => [] },
)
const projectNames = computed(() =>
  Object.fromEntries(
    props.projects.map((project) => [
      project.project_id,
      project.project_name || project.jira_project_key,
    ]),
  ),
)
const title = computed(() =>
  props.metric === 'duration' ? 'Average Duration' : 'Average Completion',
)
const { daysBack, history, loading, error, loadHistory } = useProjectHistory({
  request: async (days) => {
    const metric = props.metric
    const response =
      metric === 'duration'
        ? await getProjectDurationAverages(days)
        : await getProjectHistoryAverages(days)
    return overallChartData(response, metric)
  },
  sources: [() => props.metric],
  errorMessage: () => `Unable to load ${title.value.toLowerCase()} history.`,
})
</script>

<template>
  <section
    class="average-history-panel"
    :aria-label="title"
    :aria-busy="loading"
  >
    <header class="average-header">
      <h3>{{ title }}</h3>
    </header>
    <div class="average-body">
      <HistorySparkline
        v-if="!loading && !error && history"
        variant="average"
        :metric="metric"
        :overall-history="history ?? undefined"
        :project-names="projectNames"
        :days-back="daysBack"
        :height="400"
        @update:days-back="loadHistory($event)"
      >
        <template #after-stats>
          <HistoryAdditions
            v-if="history"
            v-model:expanded="additionsExpanded"
            :history="history"
            :project-names="projectNames"
            :range="daysBack"
            @select-project="emit('select-project', $event)"
          />
        </template>
      </HistorySparkline>
      <div v-else-if="loading" class="average-message">
        <UniLoading size="35" :label="`Loading ${title.toLowerCase()}`" />
      </div>
      <div v-else-if="error" class="average-message">
        <UniErrorRetry :message="error" @retry="loadHistory()" />
      </div>
      <div v-else class="average-message">
        No {{ title.toLowerCase() }} history available.
      </div>
    </div>
  </section>
</template>

<style scoped>
.average-history-panel {
  display: flex;
  flex-direction: column;
  align-self: start;
  min-width: 0;
  overflow: hidden;
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 10px;
  background: linear-gradient(
    145deg,
    rgba(20, 82, 126, 0.7),
    rgba(8, 41, 68, 0.9)
  );
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
  color: #eef7ff;
}

.average-header {
  flex-shrink: 0;
  padding: 16px 16px 8px;
}

.average-header h3 {
  margin: 0;
  font-size: 18px;
}

.average-body {
  min-height: 0;
}

.average-message {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  margin: 0;
  padding: 16px;
  color: #b4ccee;
  text-align: center;
}
</style>
