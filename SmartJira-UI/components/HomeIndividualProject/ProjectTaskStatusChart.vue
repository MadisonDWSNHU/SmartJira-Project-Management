<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed } from 'vue'
import {
  Chart as ChartJS,
  ArcElement,
  Tooltip,
  type ChartOptions,
} from 'chart.js'
import { Doughnut } from 'vue-chartjs'
import type { TaskListResponse } from '~/services/tasks'

ChartJS.register(ArcElement, Tooltip)
const props = defineProps<{
  tasks: TaskListResponse | null
  loading: boolean
}>()
const emit = defineEmits<{ (event: 'retry'): void }>()
const statuses = computed(() => [
  {
    label: 'Completed',
    count: props.tasks?.completed_task_count ?? 0,
    color: '#68e9b0',
  },
  {
    label: 'Open',
    count: props.tasks?.remaining_tasks_count ?? 0,
    color: '#facc15',
  },
  {
    label: 'In progress',
    count: props.tasks?.in_progress_tasks_count ?? 0,
    color: '#2da9fa',
  },
  {
    label: 'Blocked',
    count: props.tasks?.blocked_task_count ?? 0,
    color: '#ff6b78',
  },
])
const data = computed(() => ({
  labels: statuses.value.map((status) => status.label),
  datasets: [
    {
      data: statuses.value.map((status) => status.count),
      backgroundColor: statuses.value.map((status) => status.color),
      borderColor: '#0c1f33',
      borderWidth: 2,
      hoverOffset: 5,
    },
  ],
}))
const options: ChartOptions<'doughnut'> = {
  responsive: true,
  maintainAspectRatio: false,
  cutout: '65%',
  layout: { padding: 8 },
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: {
        label: (item) => `${item.parsed} tasks`,
      },
    },
  },
}
const chartLabel = computed(() =>
  statuses.value
    .map((status) => `${status.count} ${status.label.toLowerCase()}`)
    .join(', '),
)
const hasTasks = computed(() =>
  statuses.value.some((status) => status.count > 0),
)
</script>

<template>
  <section
    class="status-panel"
    aria-labelledby="project-status-title"
    :aria-busy="loading"
  >
    <header>
      <h3 id="project-status-title">Tasks by status</h3>
    </header>
    <div v-if="loading" class="status-message">
      <UniLoading size="28" label="Loading task statuses" />
    </div>
    <div v-else-if="!tasks" class="status-message">
      <UniErrorRetry
        message="Task statuses unavailable."
        @retry="emit('retry')"
      />
    </div>
    <template v-else>
      <div v-if="hasTasks" class="status-chart">
        <Doughnut
          :data="data"
          :options="options"
          role="img"
          :aria-label="`Task statuses: ${chartLabel}`"
        />
      </div>
      <p v-else class="status-message">No tasks to display.</p>
      <ul class="status-legend" aria-label="Task counts by status">
        <li v-for="status in statuses" :key="status.label">
          <i :style="{ backgroundColor: status.color }" aria-hidden="true" />
          <span>{{ status.label }}</span>
          <strong>{{ status.count }}</strong>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.status-panel {
  min-width: 0;
  padding: 20px;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
  color: #eef7ff;
}

.status-panel h3 {
  margin: 0;
  font-size: 17px;
}

.status-chart {
  height: 190px;
  max-width: 240px;
  margin: 0 auto;
}

.status-message {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 190px;
  color: #a0bfdf;
  font-size: 13px;
}

.status-legend {
  display: grid;
  gap: 9px;
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
}

.status-legend li {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #c7dcef;
}

.status-legend i {
  width: 9px;
  height: 9px;
  flex-shrink: 0;
  border-radius: 50%;
}

.status-legend strong {
  margin-left: auto;
  color: #eef7ff;
  font-variant-numeric: tabular-nums;
}
</style>
