<script setup lang="ts">
import { computed } from 'vue'
import UniLoading from '~/components/Universal/Uni-loading.vue'
import type { TaskListResponse } from '~/services/tasks'
import { buildBurnup } from '~/utils/HomeIndividualProject/individualProjectOverview'
import { getTMinusScheduleCounts } from '~/utils/TChartPage/tMinusGantt'

const props = defineProps<{
  tasks: TaskListResponse | null
  today: Date
  loading: boolean
}>()

const burnup = computed(() =>
  props.tasks
    ? buildBurnup({
        countHistory: props.tasks.count_history,
        today: props.today,
      })
    : [],
)

const metrics = computed(() => {
  const taskData = props.tasks
  const scheduleCounts = taskData
    ? getTMinusScheduleCounts(taskData.tasks)
    : null

  const scopeValues = burnup.value.flatMap((point) =>
    point.scopeChange != null ? [point.scopeChange] : [],
  )
  const scopeChange = scopeValues.length
    ? scopeValues.reduce((sum, value) => sum + value, 0)
    : null

  return [
    {
      label: 'Scope change',
      value:
        scopeChange === null
          ? '--'
          : `${scopeChange > 0 ? '+' : ''}${scopeChange} tasks`,
      tone: 'warning',
    },
    {
      label: 'Late',
      value: scheduleCounts?.late ?? '--',
      tone: 'negative',
    },
    {
      label: 'At Risk',
      value: scheduleCounts?.atRisk ?? '--',
      tone: 'warning',
    },
    {
      label: 'In progress',
      value: taskData?.in_progress_tasks_count ?? '--',
      tone: 'info',
    },
    {
      label: 'Dependency conflicts',
      value: scheduleCounts?.dependencyConflicts ?? '--',
      tone: 'warning',
    },
    {
      label: 'Completed',
      value: taskData
        ? `${taskData.completed_task_count} / ${taskData.number_of_tasks}`
        : '--',
      tone: 'positive',
    },
  ]
})
</script>

<template>
  <div class="metric-grid" :aria-busy="loading">
    <article v-for="metric in metrics" :key="metric.label" class="metric-card">
      <h3>{{ metric.label }}</h3>

      <UniLoading
        v-if="loading"
        :label="`Loading ${metric.label.toLowerCase()}`"
      />
      <strong v-else :class="metric.tone">
        {{ metric.value }}
      </strong>
    </article>
  </div>
</template>

<style scoped>
/* Display all six project metrics in equal-width columns on wide screens. */
.metric-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 14px;
}

/* Give each project metric a bordered card with a dark blue background. */
.metric-card {
  min-width: 0;
  padding: 12px 14px;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
}

/* Style metric names as compact uppercase headings. */
.metric-card h3 {
  margin: 0;
  color: #99b6d6;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

/* Emphasize each metric value beneath its heading. */
.metric-card strong {
  display: block;
  margin-top: 8px;
  color: #f3f6ff;
  font-size: 24px;
  line-height: 1.2;
}

/* Use red for negative metrics such as late tasks. */
.metric-card .negative {
  color: #ef6b6b;
}

/* Use amber for warning metrics such as scope changes and risks. */
.metric-card .warning {
  color: #f5b544;
}

/* Use blue for informational metrics such as tasks in progress. */
.metric-card .info {
  color: #4aa3ff;
}

/* Use green for positive metrics such as completed tasks. */
.metric-card .positive {
  color: #3ecf8e;
}

/* Reduce the number of metric columns at tablet widths. */
@media (max-width: 1100px) {
  /* Show three metric cards per row. */
  .metric-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

/* Adapt the metric grid to phone-sized screens. */
@media (max-width: 600px) {
  /* Show two metric cards per row. */
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
