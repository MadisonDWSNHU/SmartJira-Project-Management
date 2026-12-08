<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, useId } from 'vue'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
  type ChartData,
  type ChartOptions,
  type Plugin,
} from 'chart.js'
import { Line } from 'vue-chartjs'
import type { BurnupPoint } from '~/utils/HomeIndividualProject/individualProjectOverview'
import type { TaskListResponse } from '~/services/tasks'
import { buildBurnupTaskGroups } from '~/utils/HomeIndividualProject/burnupTaskGroups'
import BurnupViewTasks from '~/components/HomeIndividualProject/BurnupViewTasks.vue'
import { taskSelectionKey } from '~/utils/TasksPage/taskHighlights'

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
)
const componentId = useId()
const headingId = `${componentId}-burnup-title`
const props = defineProps<{
  projectId: number
  points: BurnupPoint[]
  tasks: TaskListResponse | null
  loading: boolean
}>()
const emit = defineEmits<{ (event: 'retry'): void }>()

const taskGroups = computed(() =>
  buildBurnupTaskGroups(props.tasks?.tasks ?? []),
)

const scopeColor = '#2da9fa'
const completedColor = '#68e9b0'
const addedColor = '#facc15'
const remainingColor = '#ff6b78'

const remainingTasks = computed(() => {
  const count = props.tasks?.remaining_tasks_count
  return typeof count === 'number' && Number.isFinite(count) && count >= 0
    ? count
    : null
})

const data = computed<ChartData<'line'>>(() => ({
  labels: props.points.map((point) => point.label),
  datasets: [
    {
      label: 'Total scope (cumulative)',
      data: props.points.map((point) => point.scope),
      borderColor: scopeColor,
      backgroundColor: 'rgba(45, 169, 250, 0.07)',
      pointBackgroundColor: scopeColor,
      fill: true,
      clip: false,
      borderWidth: 3,
      pointRadius: 5,
      pointHoverRadius: 7,
      tension: 0,
      spanGaps: false,
    },
    {
      label: 'Completed (cumulative)',
      data: props.points.map((point) => point.completed),
      borderColor: completedColor,
      pointBackgroundColor: completedColor,
      clip: false,
      borderWidth: 3,
      pointRadius: 5,
      pointHoverRadius: 7,
      tension: 0,
      spanGaps: false,
    },
  ],
}))

const options: ChartOptions<'line'> = {
  responsive: true,
  maintainAspectRatio: false,
  interaction: { mode: 'index', intersect: false },
  layout: {
    padding: ({ chart }) => ({
      top: 48,
      right: chart.width < 600 ? 32 : 180,
      bottom: 24,
      left: 24,
    }),
  },
  plugins: {
    legend: { display: false },
    tooltip: {
      callbacks: {
        afterBody: (items) => {
          const change = props.points[items[0]?.dataIndex ?? -1]?.scopeChange
          return change
            ? `Scope change: ${change > 0 ? '+' : ''}${change} tasks`
            : 'Scope change: --'
        },
      },
    },
  },
  scales: {
    x: {
      offset: false,
      ticks: {
        color: '#a0bfdf',
        autoSkip: false,
        maxRotation: 0,
        font: { size: 13 },
      },
      grid: { color: 'rgba(160,191,223,0.08)', offset: false },
      border: { color: '#294760' },
    },
    y: {
      beginAtZero: true,
      grace: '20%',
      ticks: {
        color: '#a0bfdf',
        precision: 0,
        padding: 24,
        font: { size: 15 },
      },
      grid: { color: 'rgba(160,191,223,0.12)' },
      border: { display: false },
      title: {
        display: true,
        text: 'Task count',
        color: '#a0bfdf',
        font: { size: 15 },
      },
    },
  },
}

const labels: Plugin<'line'> = {
  id: 'projectBurnupLabels',
  beforeDatasetsDraw(chart) {
    const { ctx, chartArea, scales } = chart
    ctx.save()
    ctx.strokeStyle = addedColor
    ctx.lineWidth = 2
    ctx.setLineDash([6, 4])
    props.points.forEach((point, index) => {
      if (!point.scopeChange) return
      const x = scales.x!.getPixelForValue(index)
      ctx.beginPath()
      ctx.moveTo(x, chartArea.top)
      ctx.lineTo(x, chartArea.bottom)
      ctx.stroke()
    })
    ctx.restore()
  },
  afterDatasetsDraw(chart) {
    const { ctx } = chart
    ctx.save()
    ctx.font = '600 16px sans-serif'
    ctx.textAlign = 'center'
    chart.data.datasets.forEach((dataset, datasetIndex) => {
      if (!chart.isDatasetVisible(datasetIndex)) return
      ctx.fillStyle = datasetIndex === 0 ? scopeColor : completedColor
      chart.getDatasetMeta(datasetIndex).data.forEach((element, index) => {
        const value = dataset.data[index]
        if (typeof value !== 'number') return
        const { x, y } = element.getProps(['x', 'y'], false)
        const text = String(value)
        const halfWidth = ctx.measureText(text).width / 2
        const textX = Math.max(
          halfWidth + 8,
          Math.min(chart.width - halfWidth - 8, x),
        )
        const preferredY = y + (datasetIndex === 0 ? -16 : 26)
        const textY = Math.min(chart.chartArea.bottom - 12, preferredY)
        ctx.fillText(text, textX, textY)
      })
    })

    ctx.font = '600 12px sans-serif'
    ctx.fillStyle = addedColor
    props.points.forEach((point, index) => {
      if (!point.scopeChange) return
      const x = chart.scales.x!.getPixelForValue(index)
      const text = `Tasks ${point.scopeChange > 0 ? '+' : ''}${point.scopeChange}`
      const halfWidth = ctx.measureText(text).width / 2
      const textX = Math.max(
        halfWidth + 8,
        Math.min(chart.width - halfWidth - 8, x),
      )
      ctx.fillText(text, textX, chart.chartArea.top - 26)
    })
    ctx.font = '600 16px sans-serif'

    // Use the plotted point coordinates so annotations stay aligned on resize and animation.
    const scopeVisible = chart.isDatasetVisible(0)
    const completedVisible = chart.isDatasetVisible(1)
    const scopeDots = chart.getDatasetMeta(0).data
    const completedDots = chart.getDatasetMeta(1).data
    const arrowHead = (
      x: number,
      y: number,
      direction: -1 | 1,
      size: number,
    ) => {
      ctx.beginPath()
      ctx.moveTo(x, y)
      ctx.lineTo(x - size, y - direction * size * 1.6)
      ctx.lineTo(x + size, y - direction * size * 1.6)
      ctx.closePath()
      ctx.save()
      ctx.strokeStyle = '#0c1f33'
      ctx.lineWidth = 4
      ctx.lineJoin = 'round'
      ctx.stroke()
      ctx.restore()
      ctx.fill()
    }
    const drawArrow = (
      x: number,
      top: number,
      bottom: number,
      color: string,
    ) => {
      ctx.save()
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo(x, top)
      ctx.lineTo(x, bottom)
      ctx.strokeStyle = '#0c1f33'
      ctx.lineWidth = 9
      ctx.stroke()
      ctx.strokeStyle = color
      ctx.lineWidth = 3.5
      ctx.stroke()
      ctx.fillStyle = color
      const headSize = Math.min(7, (bottom - top) / 4)
      arrowHead(x, top, -1, headSize)
      arrowHead(x, bottom, 1, headSize)
      ctx.restore()
    }
    const drawLabel = (
      firstLine: string,
      secondLine: string,
      textX: number,
      centerY: number,
      color: string,
    ) => {
      ctx.save()
      const textWidth = Math.max(
        ctx.measureText(firstLine).width,
        ctx.measureText(secondLine).width,
      )
      textX = Math.max(18, Math.min(textX, chart.width - textWidth - 18))
      centerY = Math.max(32, Math.min(centerY, chart.height - 32))
      const boxX = textX - 10
      ctx.beginPath()
      ctx.roundRect(boxX, centerY - 28, textWidth + 20, 56, 7)
      ctx.fillStyle = '#0c1f33'
      ctx.fill()
      ctx.strokeStyle = color
      ctx.lineWidth = 1.5
      ctx.stroke()
      ctx.fillStyle = color
      ctx.textAlign = 'left'
      ctx.fillText(firstLine, textX, centerY - 10)
      ctx.fillText(secondLine, textX, centerY + 10)
      ctx.restore()
    }
    ctx.textBaseline = 'middle'

    const lastIndex = props.points.length - 1
    const last = props.points[lastIndex]

    const remaining = remainingTasks.value
    if (
      scopeVisible &&
      completedVisible &&
      last?.scope != null &&
      last.completed != null &&
      remaining !== null
    ) {
      const scopeDot = scopeDots[lastIndex]
      const completedDot = completedDots[lastIndex]
      if (scopeDot && completedDot) {
        const scope = scopeDot.getProps(['x', 'y'], false)
        const completed = completedDot.getProps(['x', 'y'], false)
        // Separate the remaining arrow from the data points and scope-change marker.
        const narrow = chart.width < 600
        const x = scope.x + (narrow ? -22 : 22)
        const top = scope.y + 2
        const bottom = completed.y - 2
        // Hide arrows unless there is room for both heads and a visible shaft.
        const minimumArrowGap = 32
        if (remaining > 0 && bottom - top >= minimumArrowGap) {
          drawArrow(x, top, bottom, remainingColor)
        }
        const text = `${remaining} tasks`
        const textWidth = Math.max(
          ctx.measureText(text).width,
          ctx.measureText('remaining').width,
        )
        const textX = narrow ? x - textWidth - 24 : x + 24
        drawLabel(text, 'remaining', textX, (top + bottom) / 2, remainingColor)
      }
    }
    ctx.restore()
  },
}

const scopeChanges = computed(() =>
  props.points.filter((point) => point.scopeChange),
)
const scopeChangeLabel = computed(() => {
  if (!scopeChanges.value.length) return '--'
  const count = scopeChanges.value.reduce(
    (sum, point) => sum + (point.scopeChange ?? 0),
    0,
  )
  return count === 0 ? '--' : count.toLocaleString()
})
const totals = computed(() => [
  {
    label: 'Total scope',
    value: props.points.at(-1)?.scope ?? '--',
    tone: 'scope',
  },
  {
    label: 'Completed',
    value: props.tasks?.completed_task_count ?? '--',
    tone: 'completed',
  },
  {
    label: 'Remaining',
    value: remainingTasks.value ?? '--',
    tone: 'remaining',
  },
])
const chartAriaLabel = computed(() => {
  const dailyCounts = props.points.map(
    (point) =>
      `${point.date}: total scope ${point.scope ?? 'unavailable'}, ` +
      `completed ${point.completed ?? 'unavailable'}, ` +
      `tasks added ${point.scopeChange ?? 'unavailable'}.`,
  )
  return [
    'Rolling five-day project burnup chart ending today, showing historical task scope and completed tasks, with yellow dashed markers for tasks added.',
    ...dailyCounts,
  ].join(' ')
})
</script>

<template>
  <section
    class="burnup-panel"
    :aria-labelledby="headingId"
    :aria-busy="loading"
  >
    <header class="burnup-header">
      <div class="burnup-heading">
        <h3 :id="headingId">Project burnup</h3>
      </div>
      <div class="chart-legend">
        <span><i class="scope-key" aria-hidden="true" />Total scope</span>
        <span><i class="completed-key" aria-hidden="true" />Completed</span>
        <span
          >Scope change:
          <span class="scope-change-value">{{ scopeChangeLabel }}</span></span
        >
      </div>
    </header>
    <div class="burnup-body">
      <div class="chart-area">
        <div v-if="loading" class="chart-message">
          <UniLoading size="32" label="Loading project burnup" />
        </div>
        <div v-else-if="!tasks" class="chart-message">
          <UniErrorRetry
            message="Task totals are unavailable."
            @retry="emit('retry')"
          />
        </div>
        <p v-else-if="!points.length" class="chart-message">
          No count history with non-null task counts is available yet.
        </p>
        <template v-else>
          <div class="chart-scroll">
            <div class="burnup-chart">
              <Line
                :data="data"
                :options="options"
                :plugins="[labels]"
                role="img"
                :aria-label="chartAriaLabel"
              />
            </div>
          </div>
        </template>
      </div>
      <dl class="burnup-totals">
        <div v-for="total in totals" :key="total.label" :class="total.tone">
          <dt>{{ total.label }}</dt>
          <dd>{{ total.value }}</dd>
        </div>
      </dl>
    </div>
    <section
      v-if="tasks"
      class="task-groups"
      aria-label="Current in progress, open, and blocked task groups"
    >
      <details
        v-for="group in taskGroups"
        :key="group.key"
        class="task-group"
        :class="group.key"
        :style="{ '--task-status-color': group.color }"
        :open="group.key === 'in_progress'"
      >
        <summary class="task-group-heading">
          <span class="chevron" aria-hidden="true"></span>
          <span class="status-title">{{ group.title }}</span>
          <span class="task-count">{{ group.tasks.length }}</span>
          <BurnupViewTasks
            :project-id="projectId"
            :status="group.key"
            :disabled="!group.tasks.length"
            @click.stop
            @keydown.stop
          />
        </summary>

        <div v-if="group.tasks.length" class="task-group-content">
          <div class="task-row task-row-header">
            <span>Task</span>
            <span>Assignee</span>
            <span>Duration</span>
          </div>

          <div
            v-for="(task, index) in group.tasks"
            :key="task.task_id ?? task.jira_issue_id ?? `${group.key}-${index}`"
            class="task-row"
          >
            <button
              v-if="taskSelectionKey(task)"
              type="button"
              class="task-name-button"
              @click="
                navigateTo({
                  path: '/tasks',
                  query: {
                    project_id: String(projectId),
                    selected_task: taskSelectionKey(task),
                  },
                })
              "
            >
              {{ task.task_name || 'Untitled task' }}
            </button>
            <span v-else>{{ task.task_name || 'Untitled task' }}</span>
            <span>{{ task.assignee || 'Unassigned' }}</span>
            <span>{{ task.duration || '--' }}</span>
          </div>
        </div>

        <p v-else class="empty-group">
          No {{ group.title.toLowerCase() }} tasks.
        </p>
      </details>
    </section>
  </section>
</template>

<style scoped>
.burnup-panel {
  min-width: 0;
  padding: 24px;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
  color: #eef7ff;
}

.burnup-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 18px;
}

.burnup-header h3 {
  margin: 0;
  font-size: 26px;
}

.burnup-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px 24px;
  min-width: 0;
}

.chart-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 24px;
  color: #c7dcef;
  font-size: 15px;
}

.chart-legend > span {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.chart-legend i {
  width: 24px;
  height: 3px;
  position: relative;
  background: currentColor;
}

.chart-legend i::after {
  content: '';
  position: absolute;
  width: 9px;
  height: 9px;
  top: -3px;
  left: 8px;
  border-radius: 50%;
  background: currentColor;
}

.scope-key {
  color: #2da9fa;
}

.completed-key {
  color: #68e9b0;
}

.scope-change-value {
  color: v-bind(addedColor);
  font-variant-numeric: tabular-nums;
}

.burnup-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 180px;
  gap: 28px;
  margin-top: 24px;
  align-items: center;
}

.chart-area {
  min-width: 0;
}

.chart-scroll {
  overflow-x: auto;
}

.burnup-chart {
  height: 370px;
  width: 100%;
  min-width: 0;
}

.chart-message {
  min-height: 370px;
  display: flex;
  justify-content: center;
  align-items: center;
  color: #a0bfdf;
  font-size: 14px;
}

.burnup-totals {
  display: grid;
  gap: 16px;
  margin: 0;
}

.burnup-totals > div {
  padding: 18px 20px;
  border-radius: 10px;
  border: 1px solid;
}

.burnup-totals dt {
  font-size: 14px;
  font-weight: 600;
}

.burnup-totals dd {
  margin: 6px 0 0;
  font-size: 38px;
  font-weight: 700;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.scope {
  color: #6bc4ff;
  background: rgba(45, 169, 250, 0.1);
  border-color: rgba(45, 169, 250, 0.24) !important;
}

.completed {
  color: #68e9b0;
  background: rgba(104, 233, 176, 0.09);
  border-color: rgba(104, 233, 176, 0.24) !important;
}

.remaining {
  color: #ff6b78;
  background: rgba(255, 107, 120, 0.09);
  border-color: rgba(255, 107, 120, 0.24) !important;
}

@media (max-width: 1000px) {
  .burnup-body {
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }

  .burnup-totals {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .burnup-panel {
    padding: 18px;
  }

  .burnup-header h3 {
    font-size: 20px;
  }

  .burnup-totals {
    gap: 8px;
  }

  .burnup-totals > div {
    padding: 14px 10px;
  }

  .burnup-totals dd {
    font-size: 28px;
  }

  .burnup-totals dt {
    font-size: 12px;
  }
}
.task-groups {
  display: grid;
  gap: 8px;
  margin-top: 12px;
  color: #eef7ff;
}

.task-group {
  overflow: hidden;
  border: 1px solid;
  border-color: color-mix(in srgb, var(--task-status-color) 80%, transparent);
  border-radius: 9px;
  background: rgba(12, 31, 51, 0.55);
}

.task-group-heading {
  background: color-mix(in srgb, var(--task-status-color) 12%, transparent);
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 38px;
  padding: 6px 14px;
  cursor: pointer;
  list-style: none;
  font-weight: 700;
}

.task-group-heading::-webkit-details-marker {
  display: none;
}

.chevron {
  width: 9px;
  height: 9px;
  border-right: 2px solid #a0bfdf;
  border-bottom: 2px solid #a0bfdf;
  transform: rotate(-45deg);
}

.task-group[open] .chevron {
  transform: rotate(45deg);
}

.task-group .status-title {
  color: var(--task-status-color);
}

.task-count {
  min-width: 24px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--task-status-color);
  color: #0c1f33;
  text-align: center;
  font-size: 13px;
}

.task-group-content {
  padding: 0 20px 10px 28px;
}

.task-row {
  display: grid;
  grid-template-columns: 1.3fr 0.75fr 0.3fr;
  gap: 16px;
  align-items: center;
  min-height: 30px;
  border-top: 1px solid rgba(160, 191, 223, 0.18);
  color: #c7dcef;
}

.task-row-header {
  color: #a0bfdf;
  font-weight: 700;
}
.task-name-button {
  min-width: 0;
  padding: 0;
  border: none;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: none;
  overflow-wrap: anywhere;
  cursor: pointer;
}
.task-name-button:hover {
  color: #8ecbf5;
}
.task-name-button:focus-visible {
  outline: 2px solid #8ecbf5;
  outline-offset: 3px;
  border-radius: 2px;
}

.empty-group {
  margin: 0;
  padding: 10px 28px;
  color: #a0bfdf;
}

@media (max-width: 600px) {
  .task-row {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .task-row-header span:nth-child(2),
  .task-row span:nth-child(2) {
    display: none;
  }
}
</style>
