<script setup lang="ts">
import { computed } from 'vue'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend,
  type Plugin,
  type TooltipItem,
} from 'chart.js'

import { Line } from 'vue-chartjs'
import RollingNumber from '~/components/HomePage/RollingNumber.vue'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import { latestProgressChange } from '~/utils/HomePage/historyChanges'
import {
  calendarDaysBetween,
  historyRangeStartDate,
} from '~/utils/HomePage/historyRange'
import {
  hourlyHistoryPoints,
  latestHourlyChange,
} from '~/utils/HomePage/hourlyHistory'
import {
  historyEventMarkers,
  type OverallChartData,
  type HistoryEvent,
} from '~/utils/Projects/overallHistory'

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Tooltip,
  Legend,
)

// Progress fractions display as percentages; duration values stay in days.
type DailyAverages = Record<string, number | null>

const props = withDefaults(
  defineProps<{
    dailyValues?: DailyAverages
    overallHistory?: OverallChartData
    projectHistory?: OverallChartData
    projectNames?: Record<number, string>
    dailyChanges?: Record<string, number | null>
    hourlyValues?: DailyAverages
    hourlyChanges?: Record<string, number | null>
    scopeChanges?: Record<string, number>
    daysBack: number
    height?: number
    compact?: boolean
    color?: string
    variant?: 'average' | 'project'
    metric?: 'progress' | 'duration'
  }>(),
  {
    variant: 'average',
    metric: 'progress',
    dailyValues: () => ({}),
    projectNames: () => ({}),
  },
)

const isDuration = computed(() => props.metric === 'duration')
const isHourly = computed(() => props.daysBack === 1)
const suppliedHistory = computed(
  () => props.projectHistory ?? props.overallHistory,
)
const changePeriod = computed(() => (isHourly.value ? 'Hourly' : 'Daily'))
const hourlyPoints = computed(() => hourlyHistoryPoints(props.hourlyValues))
const valueLabel = computed(() =>
  isDuration.value
    ? 'Average duration'
    : props.variant === 'project'
      ? 'Progress'
      : 'Average',
)
const valueSuffix = computed(() => (isDuration.value ? ' d' : '%'))
const summaryLabel = computed(() =>
  isDuration.value
    ? 'Current average duration'
    : props.variant === 'project'
      ? 'Current progress'
      : 'Current Average',
)
const formatValue = (value: number | null) =>
  value === null ? '--' : `${value.toFixed(2)}${valueSuffix.value}`
const durationLimit = 6

const options = computed(() => {
  const textColor = '#f6fbff'
  const gridColor = 'rgba(219, 219, 219, 0.2)'

  return {
    responsive: true,
    maintainAspectRatio: false,
    layout: { padding: { top: scopeMarkers.value.length ? 36 : 0, right: 8 } },
    interaction: {
      mode: 'index',
      axis: 'x',
      intersect: false,
    },
    plugins: {
      legend: {
        display: false,
      },
      tooltip: {
        mode: 'index',
        intersect: false,
        displayColors: false,

        // Show only the primary series, excluding the "Previous" dataset.
        filter: (item: TooltipItem<'line'>) =>
          item.datasetIndex === 0 &&
          typeof chartValues.value[item.dataIndex] === 'number',

        callbacks: {
          title: (items: TooltipItem<'line'>[]) => {
            const item = items[0]
            if (!item) return ''

            const date = chartDates.value[item.dataIndex]
            return date ? formatHoverDate(date) : ''
          },

          label: (item: TooltipItem<'line'>) => {
            const average = chartValues.value[item.dataIndex]
            return average === null || average === undefined
              ? `${valueLabel.value}: No data`
              : `${valueLabel.value}: ${formatValue(average)}`
          },
          afterLabel: (item: TooltipItem<'line'>) => {
            const date = chartDates.value[item.dataIndex]
            if (!date) return ''
            const day =
              suppliedHistory.value?.points[item.dataIndex]?.day ??
              formatDateKey(date)
            return scopeMarkers.value
              .filter((marker) => marker.day === day)
              .flatMap((marker) => [
                marker.timestamp
                  ? `${marker.label} · ${new Date(marker.timestamp).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', second: '2-digit' })}`
                  : marker.label,
                ...(marker.projects ?? []).map(
                  (project) =>
                    `${props.projectNames[project.projectId] || `Project ${project.projectId}`}: +${project.count}`,
                ),
              ])
          },
        },
      },
    },
    scales: {
      x: {
        display: true,
        offset: props.daysBack === 1,
        ticks: {
          color: textColor,
          autoSkip: props.daysBack !== 180 && props.daysBack !== 365,
          maxRotation: 0,
          maxTicksLimit: isHourly.value ? 8 : undefined,
        },
        grid: {
          display: false,
        },
      },
      y: {
        display: true,
        min: 0,
        max: isDuration.value ? durationLimit : 100,
        title: { display: isDuration.value, text: 'Days', color: textColor },
        ticks: {
          color: textColor,
          stepSize: isDuration.value ? 1 : 20,
          autoSkip: !isDuration.value,
          callback: (value: string | number) =>
            isDuration.value && Number(value) % 2 !== 0 ? '' : value,
        },
        grid: {
          color: gridColor,
        },
      },
    },
  }
})

const rangeOptions = [
  { label: '1D', value: 1 },
  { label: '5D', value: 5 },
  { label: '1M', value: 30 },
  { label: '6M', value: 180 },
  { label: 'YTD', value: 365 },
]
const toPercent = (value: number) => value * 100
const formatMonthDayLabel = (date: Date) =>
  date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
  })
const formatMonthLabel = (date: Date) =>
  date.toLocaleDateString('en-US', {
    month: 'short',
  })
const formatMonthYearLabel = (date: Date) =>
  date.toLocaleDateString('en-US', {
    month: 'short',
    year: 'numeric',
  })

const formatDateKey = (date: Date) => {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const rangeStartDate = computed(
  () =>
    suppliedHistory.value?.points[0]?.date ??
    historyRangeStartDate(props.daysBack),
)

const displayDates = computed(() => {
  if (suppliedHistory.value)
    return suppliedHistory.value.points.map((point) => point.date)
  if (isHourly.value) return hourlyPoints.value.map(({ date }) => date)
  const today = new Date()
  today.setHours(0, 0, 0, 0)

  const dayCount = calendarDaysBetween(rangeStartDate.value, today) + 1

  return Array.from({ length: dayCount }, (_, index) => {
    const date = new Date(rangeStartDate.value)
    date.setDate(date.getDate() + index)
    return date
  })
})

const displayValue = (value: number | null) =>
  value === null || !Number.isFinite(value)
    ? null
    : isDuration.value
      ? value
      : toPercent(value)

const values = computed(() => {
  if (suppliedHistory.value)
    return suppliedHistory.value.points.map((point) =>
      displayValue(point.value),
    )
  return displayDates.value.map((date, index) => {
    const value = isHourly.value
      ? hourlyPoints.value[index]?.value
      : props.dailyValues[formatDateKey(date)]
    return typeof value === 'number' && Number.isFinite(value)
      ? isDuration.value
        ? value
        : toPercent(value)
      : null
  })
})

const recordedValues = computed(() =>
  values.value.filter((value): value is number => value !== null),
)
const hasData = computed(() => recordedValues.value.length > 0)
const latestValue = computed(() =>
  suppliedHistory.value
    ? displayValue(suppliedHistory.value.summary.current)
    : (recordedValues.value.at(-1) ?? null),
)
const previousValue = computed(() =>
  suppliedHistory.value
    ? displayValue(suppliedHistory.value.summary.previous)
    : recordedValues.value.length > 1
      ? (recordedValues.value[recordedValues.value.length - 2] ?? null)
      : latestValue.value,
)
const progressChange = computed(() => {
  if (suppliedHistory.value) {
    const change = displayValue(suppliedHistory.value.summary.change)
    return change === null ? null : Number(change.toFixed(2))
  }
  if (!hasData.value) return null
  if (isHourly.value) {
    const change = latestHourlyChange(props.hourlyChanges)
    return change === null
      ? null
      : Number((isDuration.value ? change : toPercent(change)).toFixed(2))
  }
  const change = latestProgressChange(
    props.dailyChanges,
    formatDateKey(rangeStartDate.value),
    formatDateKey(displayDates.value.at(-1) ?? new Date()),
  )
  if (!isDuration.value) return change?.percent ?? null
  const days = change ? props.dailyChanges?.[change.date] : null
  return typeof days === 'number' && Number.isFinite(days)
    ? Number(days.toFixed(2))
    : null
})
const trendDirection = computed(() => {
  if (progressChange.value === null) return 'unknown'
  if (progressChange.value > 0) return 'up'
  if (progressChange.value < 0) return 'down'
  return 'neutral'
})
const trendIcon = computed(() => {
  if (trendDirection.value === 'unknown') return 'mdi-help-circle-outline'
  if (trendDirection.value === 'up') return 'mdi-arrow-up'
  if (trendDirection.value === 'down') return 'mdi-arrow-down'
  return 'mdi-minus'
})
const highValue = computed(() =>
  suppliedHistory.value
    ? displayValue(suppliedHistory.value.summary.high)
    : hasData.value
      ? Math.max(...recordedValues.value)
      : null,
)
const lowValue = computed(() =>
  suppliedHistory.value
    ? displayValue(suppliedHistory.value.summary.low)
    : hasData.value
      ? Math.min(...recordedValues.value)
      : null,
)
const chartHeight = computed(
  () => `${Math.max((props.height ?? 360) - 150, props.compact ? 130 : 180)}px`,
)

const labels = computed(() => {
  return displayDates.value.map((date, index) => {
    if (isHourly.value)
      return date
        .toLocaleTimeString('en-US', { hour: 'numeric' })
        .replace(/\s/g, '')
        .toLowerCase()
    if (props.daysBack === 5 || props.daysBack === 30) {
      return formatMonthDayLabel(date)
    }

    if (props.daysBack === 180) {
      const previousDate = index > 0 ? displayDates.value[index - 1] : null
      if (
        previousDate &&
        previousDate.getMonth() === date.getMonth() &&
        previousDate.getFullYear() === date.getFullYear()
      ) {
        return ''
      }

      return formatMonthLabel(date)
    }

    if (props.daysBack === 365) {
      const startDate = rangeStartDate.value
      const monthOffset =
        (date.getFullYear() - startDate.getFullYear()) * 12 +
        date.getMonth() -
        startDate.getMonth()
      const previousDate = index > 0 ? displayDates.value[index - 1] : null
      const isNewMonth =
        !previousDate ||
        previousDate.getMonth() !== date.getMonth() ||
        previousDate.getFullYear() !== date.getFullYear()

      return isNewMonth && monthOffset % 3 === 0
        ? formatMonthYearLabel(date)
        : ''
    }

    return formatMonthYearLabel(date)
  })
})
const chartValues = computed(() => values.value)
const durationOverLimit = computed(
  () =>
    isDuration.value &&
    chartValues.value.some(
      (value) => typeof value === 'number' && value > durationLimit,
    ),
)
const chartDates = computed(() => displayDates.value)

const scopeMarkers = computed(() => {
  if (suppliedHistory.value) {
    return historyEventMarkers(
      suppliedHistory.value.points,
      suppliedHistory.value.events,
      isHourly.value,
    )
  }
  const events: HistoryEvent[] = Object.entries(
    props.scopeChanges ?? {},
  ).flatMap(([day, count]) =>
    Number.isFinite(count) && count !== 0
      ? [{ day, kind: 'tasks' as const, count }]
      : [],
  )
  return historyEventMarkers(
    chartDates.value.map((date) => ({
      date,
      day: formatDateKey(date),
      value: null,
    })),
    events,
  )
})

// Keep simultaneous project and task lines distinguishable at the same date.
const markerOffset = (index: number, kind: string) =>
  scopeMarkers.value.filter((marker) => marker.index === index).length > 1
    ? kind === 'projects'
      ? -2
      : 2
    : 0

const formatHoverDate = (date: Date) => {
  if (isHourly.value)
    return date.toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
    })
  return date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}
const chartData = computed(() => ({
  labels: labels.value,
  datasets: [
    {
      label: isDuration.value
        ? 'Average duration'
        : props.variant === 'project'
          ? 'Project progress'
          : isHourly.value
            ? 'Hourly Average'
            : 'Daily Average',
      data: chartValues.value.map((value) =>
        isDuration.value && value !== null
          ? Math.min(value, durationLimit)
          : value,
      ),
      borderColor: durationOverLimit.value
        ? '#ff6464'
        : (props.color ?? '#2a94ff'),
      backgroundColor: 'transparent',
      tension: isDuration.value ? 0 : 0.4,
      spanGaps: true,
      pointRadius: props.daysBack === 1 ? 4 : isDuration.value ? 3 : 0,
      pointHoverRadius: 5,
      borderWidth: 3,
    },
    {
      label: 'Previous',
      data:
        props.daysBack === 1
          ? []
          : Array(chartValues.value.length).fill(
              isDuration.value && previousValue.value !== null
                ? Math.min(previousValue.value, durationLimit)
                : previousValue.value,
            ),
      borderColor: durationOverLimit.value
        ? 'rgba(255, 100, 100, 0.45)'
        : 'rgba(255, 255, 255, 0.45)',
      borderDash: [2, 8],
      pointRadius: 0,
      pointHoverRadius: 0,
      borderWidth: 2,
    },
  ],
}))

const emit = defineEmits<{
  (e: 'update:daysBack', value: number): void
}>()

const selectedRange = computed<number>({
  get: () => props.daysBack,
  set: (value) => {
    emit('update:daysBack', value)
  },
})

const cursorPositions = new WeakMap<ChartJS<'line'>, number>()

const hoverLinePlugin: Plugin<'line'> = {
  id: 'hoverLine',

  afterEvent(chart, args) {
    const x = args.event.x

    if (args.event.type === 'mouseout' || !args.inChartArea || x === null) {
      cursorPositions.delete(chart)
    } else {
      cursorPositions.set(chart, x)
    }

    args.changed = true
  },

  afterDatasetsDraw(chart) {
    const x = cursorPositions.get(chart)
    if (x === undefined) return

    const { ctx, chartArea } = chart

    ctx.save()
    ctx.beginPath()
    ctx.setLineDash([2, 5])
    ctx.lineWidth = 1
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.7)'

    ctx.moveTo(x, chartArea.top)
    ctx.lineTo(x, chartArea.bottom)
    ctx.stroke()
    ctx.restore()
  },
}

const scopeChangePlugin: Plugin<'line'> = {
  id: 'scopeChanges',
  beforeDatasetsDraw(chart) {
    const { ctx, chartArea, scales } = chart
    if (!scopeMarkers.value.length) return
    ctx.save()
    ctx.lineWidth = 1
    ctx.setLineDash([3, 4])
    for (const marker of scopeMarkers.value) {
      ctx.strokeStyle = marker.color
      const x =
        scales.x.getPixelForValue(marker.index) +
        markerOffset(marker.index, marker.kind)
      ctx.beginPath()
      ctx.moveTo(x, chartArea.top)
      ctx.lineTo(x, chartArea.bottom)
      ctx.stroke()
    }
    ctx.restore()
  },
  afterDatasetsDraw(chart) {
    const { ctx, chartArea, scales } = chart
    if (!scopeMarkers.value.length) return
    ctx.save()
    ctx.font = '600 12px sans-serif'
    ctx.textBaseline = 'bottom'
    ctx.textAlign = 'left'
    const rowStarts = [Infinity, Infinity]
    // Lay out the latest events first so labels at the right edge remain visible.
    for (const marker of [...scopeMarkers.value].reverse()) {
      ctx.fillStyle = marker.color
      const x =
        scales.x.getPixelForValue(marker.index) +
        markerOffset(marker.index, marker.kind)
      ctx.beginPath()
      ctx.arc(x, chartArea.top - 3, 4, 0, Math.PI * 2)
      ctx.fill()
      const width = ctx.measureText(marker.label).width
      const preferredLeft = Math.max(
        chartArea.left,
        Math.min(x + 5, chartArea.right - width),
      )
      let left = preferredLeft
      let row = rowStarts.findIndex(
        (start) => preferredLeft + width + 8 <= start,
      )
      if (row === -1) {
        // Move nearby labels left within a lane instead of dropping the final label.
        row = rowStarts.findIndex(
          (start) => start - width - 8 >= chartArea.left,
        )
        if (row !== -1)
          left = Math.min(preferredLeft, rowStarts[row]! - width - 8)
      }
      if (row === -1) continue // All events remain available in the tooltip and text list.
      ctx.fillText(marker.label, left, chartArea.top - 9 - row * 14)
      rowStarts[row] = left
    }
    ctx.restore()
  },
}

const chartPlugins = [hoverLinePlugin, scopeChangePlugin]
</script>

<template>
  <div
    class="sparkline-wrapper"
    :class="{ compact, 'average-history': variant === 'average' }"
  >
    <div class="height-controller">
      <div class="sparkline-container">
        <div class="quote-summary">
          <div class="quote-metrics">
            <div class="quote-label">{{ summaryLabel }}</div>
            <div class="quote-value-row">
              <span
                class="quote-value"
                :class="{ 'duration-over-limit': durationOverLimit }"
              >
                <RollingNumber
                  v-if="latestValue !== null"
                  :value="latestValue"
                  :suffix="valueSuffix"
                />
                <span v-else aria-label="Current value unavailable">--</span>
              </span>

              <UniTooltip
                :text="
                  progressChange === null
                    ? `${changePeriod} change unavailable`
                    : `Latest ${changePeriod.toLowerCase()} ${isDuration ? 'duration' : 'progress'} change`
                "
              >
                <template #activator="{ props: tooltipProps }">
                  <span
                    v-bind="tooltipProps"
                    tabindex="0"
                    class="range-change"
                    :class="[trendDirection, { duration: isDuration }]"
                  >
                    <v-icon
                      v-if="trendDirection !== 'neutral'"
                      :icon="trendIcon"
                      size="20"
                      aria-hidden="true"
                    />

                    <RollingNumber
                      v-if="progressChange !== null && progressChange !== 0"
                      :value="progressChange"
                      signed
                      :suffix="valueSuffix"
                    />
                    <span
                      v-else-if="progressChange === 0"
                      aria-label="No change"
                      >--</span
                    >
                    <span v-else aria-label="Change unavailable">—</span>
                  </span>
                </template>
              </UniTooltip>
            </div>
          </div>

          <div class="range-tabs" aria-label="Date range">
            <button
              v-for="range in rangeOptions"
              :key="range.value"
              class="range-tab"
              :class="{ active: selectedRange === range.value }"
              :aria-pressed="selectedRange === range.value"
              type="button"
              @click="selectedRange = range.value"
            >
              {{ range.label }}
            </button>
          </div>
        </div>

        <p v-if="durationOverLimit" class="duration-limit">
          Above {{ durationLimit }} days · shown at the chart limit. Hover for
          actual duration.
        </p>
        <div class="chart-area" :style="{ height: chartHeight }">
          <Line
            v-if="hasData"
            class="sparkline"
            :data="chartData"
            :options="options"
            :plugins="chartPlugins"
          />
          <p v-else class="empty-history" role="status">
            No {{ isDuration ? 'duration' : 'progress' }} history in this range.
            Choose another date range.
          </p>
        </div>

        <ul
          v-if="scopeMarkers.length"
          class="scope-events"
          aria-label="Scope changes"
        >
          <li
            v-for="marker in scopeMarkers"
            :key="`${marker.kind}-${marker.timestamp ?? marker.day}`"
          >
            {{ marker.day }}: {{ marker.label }}
          </li>
        </ul>

        <dl v-if="variant === 'average'" class="quote-stats">
          <div>
            <dt>High</dt>
            <dd>{{ formatValue(highValue) }}</dd>
          </div>
          <div>
            <dt>Low</dt>
            <dd>{{ formatValue(lowValue) }}</dd>
          </div>
          <div>
            <dt>Previous</dt>
            <dd>{{ formatValue(previousValue) }}</dd>
          </div>
        </dl>
        <slot name="after-stats" />
      </div>
    </div>
  </div>
</template>

<style scoped>
.sparkline-wrapper {
  display: flex;
  align-items: stretch;
  height: 100%;
  padding: 1rem 1rem 0.5rem;
}

.height-controller {
  display: flex;
  height: 100%;
  width: 100%;
}

.sparkline-container {
  position: relative;
  flex: 1;
  width: 100%;
  height: 100%;
}

.average-history,
.average-history .height-controller,
.average-history .sparkline-container {
  height: auto;
}

.quote-summary {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 0.8rem;
}

.quote-metrics {
  flex: 1 1 14rem;
  min-width: 0;
}

.quote-label {
  color: rgba(255, 255, 255, 0.7);
  font-size: 1rem;
  margin-bottom: 0.15rem;
}

.quote-value-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.quote-value {
  color: #f6fbff;
  font-size: clamp(2rem, 5vw, 3.4rem);
  font-weight: 500;
  line-height: 1;
}

.quote-value.duration-over-limit {
  color: #ff6464;
}

.range-change {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  background: rgba(85, 203, 128, 0.22);
  border: 1px solid rgba(133, 226, 166, 0.45);
  border-radius: 8px;
  color: #96edb4;
  font-weight: 700;
  padding: 0.45rem 0.7rem;
}

.range-change.down,
.range-change.duration.up {
  background: rgba(247, 107, 107, 0.2);
  border-color: rgba(247, 145, 145, 0.45);
  color: #ffaaa4;
}

.range-change.duration.down {
  background: rgba(85, 203, 128, 0.22);
  border-color: rgba(133, 226, 166, 0.45);
  color: #96edb4;
}

.range-change.neutral,
.range-change.unknown {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.22);
  color: rgba(255, 255, 255, 0.72);
}

.range-tabs {
  display: grid;
  flex: 1 1 20rem;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0.25rem;
  min-width: 0;
  max-width: 100%;
}

.range-tab {
  appearance: none;
  background: transparent;
  border: 0;
  border-bottom: 3px solid transparent;
  color: rgba(255, 255, 255, 0.68);
  cursor: pointer;
  font: inherit;
  font-weight: 700;
  min-height: 2.35rem;
  padding: 0.35rem 0.5rem;
}

.range-tab:hover {
  color: #f6fbff;
}

.range-tab.active {
  border-bottom-color: #7eb5ff;
  color: #9ec7ff;
}

.chart-area {
  min-height: 180px;
  width: 100%;
}

.empty-history {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  margin: 0;
  padding: 16px;
  color: #a0bfdf;
  font-size: 14px;
  text-align: center;
}

.duration-limit {
  margin: 0 0 8px;
  color: #ff8a8a;
  font-size: 12px;
}

.sparkline {
  height: 100%;
  width: 100%;
}

.scope-events {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.quote-stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem 1rem;
  margin: 1rem 0 0;
}

.quote-stats div {
  display: flex;
  align-items: baseline;
  justify-content: flex-start;
  gap: 0.75rem;
  min-width: 0;
}

.quote-stats dt {
  color: #f6fbff;
  font-weight: 600;
}

.quote-stats dd {
  color: rgba(255, 255, 255, 0.72);
  margin: 0;
}

.compact {
  padding: 0;
  height: auto;
}

.compact .height-controller,
.compact .sparkline-container {
  height: auto;
  min-width: 0;
}

.compact .quote-summary {
  gap: 8px;
  margin-bottom: 8px;
}

.compact .quote-metrics {
  flex-basis: 100%;
}

.compact .quote-label {
  font-size: 12px;
}

.compact .quote-value {
  font-size: 28px;
}

.compact .quote-value-row {
  gap: 8px;
}

.compact .range-change {
  padding: 3px 6px;
  font-size: 12px;
}

.compact .range-tabs {
  flex-basis: 100%;
}

.compact .range-tab {
  min-height: 30px;
  padding: 3px;
  font-size: 12px;
}

.compact .chart-area {
  min-height: 130px;
}

.compact .quote-stats {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 10px;
  margin-top: 8px;
  font-size: 12px;
}

.compact .quote-stats div {
  flex-wrap: wrap;
  gap: 2px 6px;
}

@media (max-width: 760px) {
  .quote-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    width: 100%;
  }
}
</style>
