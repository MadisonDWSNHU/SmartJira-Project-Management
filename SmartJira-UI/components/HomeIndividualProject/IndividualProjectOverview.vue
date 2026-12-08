<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, ref, toRef, watch } from 'vue'
import { useProjectOverview } from '~/composables/useIndividualProjectOverview'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import ProjectBurnupChart from '~/components/HomeIndividualProject/ProjectBurnupChart.vue'
import ProjectTaskStatusChart from '~/components/HomeIndividualProject/ProjectTaskStatusChart.vue'
import AssigneeTaskCountsChart from '~/components/HomeIndividualProject/AssigneeTaskCountsChart.vue'
import ProjectMetricHistoryDialog from '~/components/HomeIndividualProject/ProjectMetricHistoryDialog.vue'
import ProjectTaskWeightChart from '~/components/HomeIndividualProject/ProjectTaskWeightChart.vue'
import {
  buildBurnup,
  buildProjectOverviewMetrics,
  formatProjectStartDate,
  projectDaysUntil,
  getProjectHealth,
} from '~/utils/HomeIndividualProject/individualProjectOverview'

import type { OverviewProject } from '~/services/projects'

const props = defineProps<{
  projectId: number
  projectName: string
  project: OverviewProject
}>()
const headingId = computed(() => `project-${props.projectId}-title`)
const {
  tasks,
  history,
  completions,
  blocked,
  today,
  loading,
  errors,
  reload: loadOverview,
} = useProjectOverview(toRef(props, 'projectId'))

const selectedHistory = ref<'progress' | 'duration' | null>(null)
watch(
  () => props.projectId,
  () => {
    selectedHistory.value = null
  },
)

const health = computed(() => getProjectHealth(props.project.project_health))
const formattedStart = computed(() =>
  formatProjectStartDate(props.project.project_start_date),
)
const formattedTarget = computed(() =>
  formatProjectStartDate(props.project.go_live_date),
)
const daysLeft = computed(() =>
  projectDaysUntil(props.project.go_live_date, today.value),
)

const burnup = computed(() =>
  tasks.value
    ? buildBurnup({
        countHistory: tasks.value.count_history,
        today: today.value,
      })
    : [],
)

const metrics = computed(() =>
  buildProjectOverviewMetrics({
    tasks: tasks.value,
    history: history.value,
    completions: completions.value,
    blocked: blocked.value,
    burnup: burnup.value,
    today: today.value,
  }),
)
</script>

<template>
  <section class="project-detail" :aria-labelledby="headingId">
    <header class="detail-header">
      <div class="detail-heading">
        <div class="title-row">
          <h2 :id="headingId">{{ projectName }}</h2>
          <UniTooltip
            v-if="health"
            text="More open tasks exist than completed."
            :disabled="health.tone !== 'red'"
          >
            <template #activator="{ props: tooltipProps }">
              <span
                v-bind="tooltipProps"
                class="risk-badge"
                :class="health.tone"
                :tabindex="health.tone === 'red' ? 0 : undefined"
              >
                <span aria-hidden="true" />{{ health.label }}
              </span>
            </template>
          </UniTooltip>
        </div>
        <p class="timestamp-caption" role="status">
          {{
            loading
              ? 'Updating project data…'
              : `Live project data · As of ${today.toLocaleTimeString([], {
                  hour: 'numeric',
                  minute: '2-digit',
                })}`
          }}
        </p>
      </div>
      <dl class="project-facts">
        <div>
          <dt>Start</dt>
          <dd>{{ formattedStart }}</dd>
        </div>
        <div>
          <dt>Target</dt>
          <dd>{{ formattedTarget }}</dd>
        </div>
        <div>
          <dt>Days left</dt>
          <dd>{{ daysLeft ?? '--' }}</dd>
        </div>
      </dl>
    </header>

    <UniErrorRetry
      v-if="errors.length"
      class="data-error"
      :message="`Unable to load ${errors.join(', ')}. Unavailable values show --.`"
      :loading="loading"
      inline
      @retry="loadOverview"
    />

    <div class="metrics-and-charts">
      <div class="metric-grid" :aria-busy="loading">
        <article
          v-for="metric in metrics"
          :key="metric.label"
          class="metric-card"
        >
          <div class="metric-heading">
            <h3>{{ metric.label }}</h3>
            <v-btn
              v-if="metric.historyMetric"
              class="metric-history-button"
              icon="mdi-eye"
              variant="text"
              size="small"
              :aria-label="`View ${metric.historyMetric === 'duration' ? 'average duration' : 'progress'} history for ${projectName}`"
              aria-haspopup="dialog"
              @click="selectedHistory = metric.historyMetric"
            />
          </div>
          <UniLoading
            v-if="loading"
            :label="`Loading ${metric.label.toLowerCase()}`"
          />
          <template v-else>
            <strong :class="metric.tone">{{ metric.value }}</strong>
            <p v-if="metric.detail">{{ metric.detail }}</p>
          </template>
        </article>
      </div>
      <ProjectTaskStatusChart
        :tasks="tasks"
        :loading="loading"
        @retry="loadOverview"
      />
      <AssigneeTaskCountsChart
        :tasks="tasks"
        :loading="loading"
        @retry="loadOverview"
      />
    </div>

    <ProjectBurnupChart
      :project-id="projectId"
      :points="burnup"
      :tasks="tasks"
      :loading="loading"
      @retry="loadOverview"
    />
    <ProjectTaskWeightChart :project-id="projectId" />
    <ProjectMetricHistoryDialog
      :model-value="selectedHistory !== null"
      :project-id="projectId"
      :project-name="projectName"
      :metric="selectedHistory ?? 'progress'"
      @update:model-value="
        (open) => {
          if (!open) selectedHistory = null
        }
      "
    />
  </section>
</template>

<style scoped>
.project-detail {
  display: grid;
  gap: 18px;
  color: #eef7ff;
}

.detail-header,
.metric-card {
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
}

.detail-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 24px;
  padding: 24px;
}

.detail-heading {
  flex: 1 1 360px;
  min-width: 0;
}

.title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
}

.title-row h2 {
  margin: 0;
  font-size: clamp(22px, 2vw, 30px);
  line-height: 1.25;
  overflow-wrap: anywhere;
}

.risk-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 5px 12px;
  border: 1px solid #80734f;
  border-radius: 999px;
  background: rgba(242, 194, 94, 0.1);
  color: #f2c25e;
  text-transform: uppercase;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.risk-badge > span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: currentColor;
}

.risk-badge.green {
  color: #96edb4;
  border-color: rgba(133, 226, 166, 0.35);
  background: rgba(85, 203, 128, 0.12);
}

.risk-badge.red {
  color: #ff8a8a;
  border-color: rgba(247, 145, 145, 0.35);
  background: rgba(247, 107, 107, 0.12);
}

.data-error {
  padding: 12px 16px;
  border: 1px solid #80734f;
  border-radius: 8px;
}

.timestamp-caption {
  margin: 10px 0 0;
  color: #a6bbd8;
  font-size: 14px;
}

.project-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
  margin: 0;
}

.project-facts dt,
.metric-card h3 {
  color: #a0bfdf;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.project-facts dd {
  margin: 4px 0 0;
  font-size: 16px;
  white-space: nowrap;
}

.metrics-and-charts {
  display: grid;
  grid-template-columns: minmax(0, 778px) repeat(2, minmax(260px, 1fr));
  gap: 8px;
  align-items: stretch;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  grid-auto-rows: 1fr;
  gap: 14px;
  min-width: 0;
}

.metric-card {
  padding: 20px;
  min-width: 0;
}

.metric-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.metric-card h3 {
  margin: 0;
}

.metric-history-button {
  flex-shrink: 0;
  margin: -8px -8px -8px 0;
  color: #99b6d6;
}

.metric-history-button:hover {
  color: #2da9fa;
}

.metric-card strong {
  display: block;
  font-size: clamp(24px, 2.3vw, 34px);
  line-height: 1.15;
}

.metric-card p {
  margin: 10px 0 0;
  color: #a0bfdf;
  font-size: 15px;
}

.metric-card .negative {
  color: #ef817e;
}

.metric-card .warning {
  color: #f2c25e;
}

.metric-card .positive {
  color: #96edb4;
}

@media (max-width: 1450px) {
  .metrics-and-charts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .metric-grid {
    grid-column: 1 / -1;
  }
}

@media (max-width: 1100px) {
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .metrics-and-charts {
    grid-template-columns: minmax(0, 1fr);
  }

  .detail-header {
    padding: 18px;
  }

  .project-facts {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    width: 100%;
    gap: 16px;
  }

  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  .metric-card {
    padding: 16px;
  }
}

@media (max-width: 380px) {
  .metric-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
