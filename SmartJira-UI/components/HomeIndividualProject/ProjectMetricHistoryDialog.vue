<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed } from 'vue'
import HistorySparkline from '~/components/HomePage/HistorySparkline.vue'
import { getProjectHistoryAveragesForProject } from '~/services/projects'
import { projectHistoryChartData } from '~/utils/Projects/projectHistory'
import { useProjectHistory } from '~/composables/useProjectHistory'

type HistoryMetric = 'progress' | 'duration'

const props = defineProps<{
  modelValue: boolean
  projectId: number
  projectName: string
  metric: HistoryMetric
}>()
const emit = defineEmits<{
  (event: 'update:modelValue', value: boolean): void
}>()
const isOpen = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
const HISTORY_TITLES = {
  progress: 'Progress history',
  duration: 'Average duration history'
} as const satisfies Record<
  HistoryMetric,
  string
>

const title = computed(() =>
  HISTORY_TITLES[props.metric]
)
const { daysBack, history, loading, error, loadHistory } = useProjectHistory({
  request: (days) => getProjectHistoryAveragesForProject(props.projectId, days),
  sources: [() => props.projectId],
  enabled: () => props.modelValue,
  errorMessage: () => 'Unable to load project history.',
})
const chartHistory = computed(() =>
  history.value
    ? projectHistoryChartData(history.value, props.metric)
    : undefined,
)
</script>

<template>
  <v-dialog
    v-model="isOpen"
    max-width="1000"
    scrollable
    :aria-labelledby="`metric-history-title-${projectId}`"
  >
    <v-card class="history-dialog">
      <header class="history-header">
        <div>
          <p>{{ projectName }}</p>
          <h2 :id="`metric-history-title-${projectId}`">{{ title }}</h2>
        </div>
        <v-btn
          icon="mdi-close"
          variant="text"
          size="small"
          aria-label="Close project history"
          @click="isOpen = false"
        />
      </header>
      <v-card-text class="history-body" :aria-busy="loading">
        <div v-if="loading" class="history-message">
          <UniLoading size="32" :label="`Loading ${title.toLowerCase()}`" />
        </div>
        <div v-else-if="error" class="history-message">
          <UniErrorRetry
            :message="error"
            :loading="loading"
            @retry="loadHistory()"
          />
        </div>
        <HistorySparkline
          v-else
          variant="project"
          :metric="metric"
          :project-history="chartHistory"
          :days-back="daysBack"
          :height="400"
          color="#2da9fa"
          @update:days-back="loadHistory($event)"
        />
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.history-dialog {
  border: 1px solid #294760;
  border-radius: 14px;
  background: linear-gradient(135deg, #0c1f33, #0a1c2f);
  color: #f3f6ff;
}

.history-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 24px;
  border-bottom: 1px solid #223d55;
}

.history-header > div {
  min-width: 0;
  overflow-wrap: anywhere;
}

.history-header p {
  margin: 0 0 6px;
  font-size: 13px;
  color: #99b6d6;
}

.history-header h2 {
  margin: 0;
  font-size: 22px;
}

.history-body {
  padding: 24px;
}

.history-message {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  margin: 0;
  color: #99b6d6;
  text-align: center;
}

@media (max-width: 600px) {
  .history-header,
  .history-body {
    padding: 16px;
  }
}
</style>
