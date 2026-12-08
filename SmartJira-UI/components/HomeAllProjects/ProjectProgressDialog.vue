<script setup lang="ts">
import HistorySparkline from '~/components/HomePage/HistorySparkline.vue'
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  getProjectHistoryAveragesForProject,
  type OverviewProject,
} from '~/services/projects'
import { projectHistoryChartData } from '~/utils/Projects/projectHistory'
import { useProjectHistory } from '~/composables/useProjectHistory'
import { useProjectDialogState } from '~/composables/useProjectDialogState'

const props = defineProps<{ project: OverviewProject; modelValue: boolean }>()
const emit = defineEmits<{
  (event: 'update:modelValue', value: boolean): void
}>()
const isOpen = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
const projectName = computed(
  () =>
    props.project.project_name ||
    props.project.jira_project_key ||
    'Unnamed project',
)
const progress = computed(() => {
  const value = props.project.current_progress
  return typeof value === 'number' && Number.isFinite(value)
    ? Math.min(100, Math.max(0, value * 100))
    : null
})
const lastSynced = computed(() => {
  const date = props.project.last_synced
    ? new Date(props.project.last_synced)
    : null
  return date && Number.isFinite(date.getTime())
    ? date.toLocaleString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : 'Not synced yet'
})
const now = ref(Date.now())
let countdownTimer: ReturnType<typeof setTimeout> | undefined

function updateCountdown() {
  now.value = Date.now()
  const deadline = props.project.nextSyncDeadline
  if (typeof deadline !== 'number' || !Number.isFinite(deadline)) return

  const remaining = deadline - now.value
  if (remaining < 60000) return

  // Update just after the displayed whole-minute count decreases.
  const delay = (remaining % 60_000) + 1
  countdownTimer = setTimeout(updateCountdown, delay)
}

watch(
  [() => props.modelValue, () => props.project.nextSyncDeadline],
  ([open]) => {
    clearTimeout(countdownTimer)
    if (open) updateCountdown()
  },
  { immediate: true },
)
onBeforeUnmount(() => {
  clearTimeout(countdownTimer)
})

const nextSync = computed(() => {
  const deadline = props.project.nextSyncDeadline
  if (typeof deadline !== 'number' || !Number.isFinite(deadline))
    return 'Not scheduled'
  const minutes = Math.floor(Math.max(0, deadline - now.value) / 60000)
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m`
})

const { daysBack: selectedDaysBack, chartType } = useProjectDialogState(
  () => props.project.project_id,
)
const {
  daysBack,
  history,
  loading: historyLoading,
  error: historyError,
  loadHistory,
} = useProjectHistory({
  request: (days) =>
    getProjectHistoryAveragesForProject(props.project.project_id, days),
  sources: [() => props.project.project_id],
  enabled: () => props.modelValue,
  errorMessage: () => 'Unable to load project history.',
  clearOnLoad: false,
  daysBack: selectedDaysBack,
})
const chartHistory = computed(() =>
  history.value
    ? projectHistoryChartData(history.value, chartType.value)
    : undefined,
)
const currentDuration = computed(() => {
  if (historyLoading.value || historyError.value || !history.value) return null
  return projectHistoryChartData(history.value, 'duration').summary.current
})
const currentValueLabel = computed(() =>
  chartType.value === 'duration' ? 'Current duration' : 'Current progress',
)
const currentValue = computed(() =>
  chartType.value === 'duration'
    ? currentDuration.value === null
      ? '—'
      : `${currentDuration.value.toFixed(2)} days`
    : progress.value === null
      ? '—'
      : `${Math.round(progress.value)}%`,
)
</script>

<template>
  <v-dialog
    v-model="isOpen"
    eager
    max-width="1120"
    scrollable
    :aria-labelledby="`project-details-title-${project.id}`"
  >
    <v-card class="project-dialog">
      <header class="dialog-header">
        <div class="dialog-title">
          <h2 :id="`project-details-title-${project.id}`">{{ projectName }}</h2>
        </div>
        <v-btn
          icon="mdi-close"
          variant="text"
          size="small"
          aria-label="Close project details"
          @click="isOpen = false"
        />
      </header>
      <v-card-text class="dialog-body">
        <header class="chart-mode-header">
          <h3>Project history</h3>
          <div
            class="chart-mode-buttons"
            role="group"
            aria-label="History chart type"
          >
            <v-btn
              variant="text"
              class="text-none"
              prepend-icon="mdi-chart-line"
              :class="{ active: chartType === 'progress' }"
              :aria-pressed="chartType === 'progress'"
              @click="chartType = 'progress'"
              >Progress</v-btn
            >
            <v-btn
              variant="text"
              class="text-none"
              prepend-icon="mdi-clock-outline"
              :class="{ active: chartType === 'duration' }"
              :aria-pressed="chartType === 'duration'"
              @click="chartType = 'duration'"
              >Duration</v-btn
            >
          </div>
        </header>
        <div class="details-layout">
          <section class="project-data" aria-label="Project information">
            <p class="data-label">Jira key</p>
            <p class="jira-key">
              {{ project.jira_project_key || 'Not linked' }}
            </p>

            <p class="data-label completion-label">{{ currentValueLabel }}</p>
            <strong class="progress-value">{{ currentValue }}</strong>
            <v-progress-linear
              v-if="chartType === 'progress'"
              :model-value="progress ?? 0"
              :aria-label="`${projectName} completion`"
              :aria-valuetext="
                progress === null
                  ? 'Progress unavailable'
                  : `${Math.round(progress)} percent complete`
              "
              color="#2da9fa"
              bg-color="#7894b5"
              :bg-opacity="0.25"
              :height="10"
              rounded
              class="completion-bar"
            />

            <dl class="sync-details">
              <div>
                <v-icon icon="mdi-clock-outline" size="20" aria-hidden="true" />
                <div>
                  <dt>Last synced</dt>
                  <dd>{{ lastSynced }}</dd>
                </div>
              </div>
              <div>
                <v-icon icon="mdi-sync" size="20" aria-hidden="true" />
                <div>
                  <dt>Next sync</dt>
                  <dd>{{ nextSync }}</dd>
                </div>
              </div>
            </dl>
          </section>

          <section
            class="project-history"
            :aria-label="`Project ${chartType} history`"
            :aria-busy="historyLoading"
          >
            <h3>
              {{
                chartType === 'duration'
                  ? 'Average duration history'
                  : 'Progress history'
              }}
            </h3>
            <div v-if="historyLoading" class="history-message">
              <UniLoading size="32" label="Loading project history" />
            </div>
            <div v-else-if="historyError" class="history-message">
              <UniErrorRetry
                :message="historyError"
                :loading="historyLoading"
                @retry="loadHistory()"
              />
            </div>
            <HistorySparkline
              v-show="!historyLoading && !historyError && chartHistory"
              variant="project"
              :metric="chartType"
              :project-history="chartHistory"
              :days-back="daysBack"
              :height="400"
              compact
              color="#2da9fa"
              @update:days-back="loadHistory($event)"
            />
          </section>
        </div>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.project-dialog {
  border: 1px solid #294760;
  border-radius: 14px;
  background: linear-gradient(135deg, #0c1f33, #0a1c2f);
  color: #f3f6ff;
}

.dialog-header {
  display: flex;
  flex-shrink: 0;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 24px;
  border-bottom: 1px solid #223d55;
}

.dialog-title {
  min-width: 0;
}

.dialog-title h2 {
  margin: 0;
  font-size: 22px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.dialog-body {
  padding: 24px;
}

.chart-mode-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 1px solid #223d55;
}

.chart-mode-header h3 {
  margin: 0;
  font-size: 16px;
}

.chart-mode-buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chart-mode-buttons .v-btn {
  border: 1px solid #294760;
  border-radius: 7px;
  color: #99b6d6;
}

.chart-mode-buttons .active {
  border-color: #2da9fa;
  background: rgba(45, 169, 250, 0.12);
  color: #b9e4ff;
}

.details-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.8fr) minmax(0, 1.6fr);
  gap: 28px;
}

.project-data,
.project-history {
  min-width: 0;
}

.data-label {
  margin: 0;
  color: #99b6d6;
  font-size: 12px;
}

.jira-key {
  margin: 5px 0 0;
  font-size: 16px;
  overflow-wrap: anywhere;
}

.completion-label {
  margin-top: 24px;
}

.progress-value {
  display: block;
  margin-top: 6px;
  font-size: 42px;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.completion-bar {
  margin-top: 14px;
}

.completion-bar :deep(.v-progress-linear__determinate) {
  border-radius: 999px;
}

.sync-details {
  display: grid;
  gap: 18px;
  margin: 24px 0 0;
  padding-top: 20px;
  border-top: 1px solid #223d55;
}

.sync-details > div {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  color: #b4ccee;
}

.sync-details dt {
  margin-bottom: 4px;
  font-size: 12px;
  color: #99b6d6;
}

.sync-details dd {
  margin: 0;
  font-size: 14px;
  color: #dfebff;
}

.project-history {
  padding-left: 28px;
  border-left: 1px solid #223d55;
}

.project-history h3 {
  margin: 0 0 18px;
  font-size: 16px;
}

.history-message {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 340px;
  color: #99b6d6;
  text-align: center;
}

@media (max-width: 800px) {
  .details-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .project-history {
    padding: 20px 0 0;
    border-left: 0;
    border-top: 1px solid #223d55;
  }
}

@media (max-width: 480px) {
  .dialog-header,
  .dialog-body {
    padding: 18px;
  }
}
</style>
