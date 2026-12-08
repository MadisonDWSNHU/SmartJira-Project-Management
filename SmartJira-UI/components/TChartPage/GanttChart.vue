<script setup lang="ts">
import {
  computed,
  nextTick,
  ref,
  shallowRef,
  watch,
  watchEffect,
  watchPostEffect,
} from 'vue'
import {
  Gantt,
  WillowDark,
  type IApi,
  type IColumnConfig,
} from '@svar-ui/vue-gantt'
import '@svar-ui/vue-gantt/all.css'
import UniLoading from '~/components/Universal/Uni-loading.vue'
import type { TaskFormatted } from '~/services/tasks'
import {
  buildTMinusGanttTasks,
  filterTMinusGanttTasks,
  type GanttTaskStatusFilter,
} from '~/utils/TChartPage/tMinusGantt'
import GanttTaskBarStyling from './GanttTaskBarStyling.vue'
import { UniColors } from '~/utils/Universal/colors'
import {
  buildTMinusScales,
  targetDate,
  tDayLabel,
} from '~/utils/TChartPage/tMinusScales'
import GanttTaskNameCell from './GanttTaskNameCell.vue'
import GanttUnscheduledAlert from './GanttUnscheduledAlert.vue'
import TaskStatusCell from './GanttStatusPill.vue'

// Vue's generated SFC component type is not structurally identical to the
// exact DefineComponent<ICellProps> type exposed by @svar-ui/vue-grid.
type GanttCell = NonNullable<IColumnConfig['cell']>
const ganttTaskNameCell = GanttTaskNameCell as unknown as GanttCell
const taskStatusCell = TaskStatusCell as unknown as GanttCell
const ganttTaskNameHeaderCell = GanttUnscheduledAlert as unknown as GanttCell

const unscheduledState = useState('t-minus-unscheduled-state', () => ({
  total: 0,
  unscheduled: 0,
  highlighted: false,
}))
const epicExpansionState = useState('t-minus-epics-expanded', () => true)

const props = defineProps<{
  tasks: TaskFormatted[]
  selectedProjectId: number | null
  zoom: string
  goLiveDate: string
  today: Date
  searchQuery: string
  taskFilter?: GanttTaskStatusFilter
  loading: boolean
}>()

const goLiveTarget = computed(() => targetDate(props.goLiveDate))
const ganttTasks = computed(() =>
  buildTMinusGanttTasks(props.tasks).map((task) => ({
    ...task,
    open:
      task.issue_type?.trim().toLowerCase() === 'epic'
        ? epicExpansionState.value
        : task.open,
    t_start: formatTDate(task.planned_start),
    t_finish: formatTDate(task.planned_end),
  })),
)
const visibleGanttTasks = computed(() =>
  filterTMinusGanttTasks(
    ganttTasks.value,
    props.searchQuery,
    props.taskFilter ?? 'all',
    props.tasks,
  ),
)
const unscheduledTaskCount = computed(
  () => visibleGanttTasks.value.filter((task) => task.type === 'undated').length,
)
const taskRows = computed(() =>
  visibleGanttTasks.value.filter((task) => task.type !== 'summary'),
)

const emptyMessage = computed(() => {
  if (!ganttTasks.value.length) return 'No tasks to display.'
  if (!props.taskFilter || props.taskFilter === 'all') {
    return 'No tasks match your search.'
  }
  return 'No tasks match the selected filters.'
})

const timelineMarkers = computed(() => {
  const goLive = goLiveTarget.value
  if (
    !goLive ||
    !['days', 'weeks', 'months', 'quarters'].includes(props.zoom)
  ) {
    return []
  }

  const goLiveMarker = {
    id: 'go-live',
    date: goLive,
    label: 'T−0',
  }

  const today = props.today
  if (!(today instanceof Date) || !Number.isFinite(today.getTime())) {
    return [goLiveMarker]
  }

  const todayLabel = tDayLabel(today, goLive)
  if (todayLabel === goLiveMarker.label) return [goLiveMarker]

  return [goLiveMarker, { id: 'today', date: today, label: todayLabel }]
})

const ganttPanel = ref<HTMLElement | null>(null)
const timelineArea = shallowRef<HTMLElement | null>(null)
const timelineLabelRoom = shallowRef<{ end: Date; datesEnd: Date }>()

type PositionedMarker = {
  id: string
  label: string
  cell: HTMLElement
  percent: number
  left: number
  labelRow?: 'top' | 'bottom'
}
const positionedMarkers = shallowRef<PositionedMarker[]>([])

function calendarDay(date: Date) {
  return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())
}

function layoutHeaderLabels(chart: HTMLElement) {
  const scale = chart.querySelector<HTMLElement>('.wx-scale')
  if (!scale) return

  // Use timeline edges so the offset stays fixed as the viewport scrolls.
  const { left, right } = scale.getBoundingClientRect()
  const labels = scale.querySelectorAll<HTMLElement>('.wx-cell > span')
  const positions = [...labels].map((label) => {
    const previous =
      Number.parseFloat(label.style.getPropertyValue('--gantt-header-shift')) ||
      0
    const bounds = label.getBoundingClientRect()
    const labelLeft = bounds.left - previous
    const labelRight = bounds.right - previous
    let shift = 0

    if (
      labelRight > left &&
      labelLeft < right &&
      bounds.width <= right - left
    ) {
      shift = Math.max(left - labelLeft, Math.min(0, right - labelRight))
    }

    return {
      label,
      previous,
      shift,
      left: labelLeft + shift,
      right: labelRight + shift,
      top: bounds.top,
      bottom: bounds.bottom,
    }
  })

  const overlays = positions.filter(({ label }) =>
    label.classList.contains('gantt-date-label'),
  )

  for (const position of positions) {
    const { label, previous, shift } = position
    if (shift !== previous) {
      label.style.setProperty('--gantt-header-shift', `${shift}px`)
    }

    if (label.matches('.tday-tick > span:not(.gantt-date-label)')) {
      const overlaps = overlays.some(
        (overlay) =>
          overlay.left < position.right &&
          overlay.right > position.left &&
          overlay.top < position.bottom &&
          overlay.bottom > position.top,
      )
      label.toggleAttribute('data-gantt-tick-overlap', overlaps)
    }
  }
}

watchPostEffect((onCleanup) => {
  const panel = ganttPanel.value
  const markers = timelineMarkers.value
  const zoom = props.zoom

  if (!panel) {
    timelineArea.value = null
    positionedMarkers.value = []
    return
  }

  let frame = 0
  let chartViewport: HTMLElement | null = null

  function measure() {
    const area = panel!.querySelector<HTMLElement>('.wx-area:has(.wx-bars)')
    const viewport = area?.closest<HTMLElement>('.wx-chart') ?? null
    if (chartViewport !== viewport) {
      if (chartViewport) resizeObserver.unobserve(chartViewport)
      if (viewport) resizeObserver.observe(viewport)
      chartViewport = viewport
    }
    timelineArea.value = area
    if (!area || !markers.length) {
      positionedMarkers.value = []
      return
    }

    const cells = [
      ...panel!.querySelectorAll<HTMLElement>(
        '.t-marker-cell:not(.gantt-label-padding)',
      ),
    ]
    const areaBounds = area.getBoundingClientRect()

    const positions = markers.flatMap<PositionedMarker>((marker) => {
      const markerDay = calendarDay(marker.date)

      for (const cell of cells) {
        const dateClass = [...cell.classList].find((name) =>
          name.startsWith('t-marker-day-'),
        )
        if (!dateClass) continue

        const start = new Date(Number(dateClass.slice('t-marker-day-'.length)))
        const end = new Date(start)

        if (zoom === 'days' || zoom === 'weeks') {
          end.setDate(end.getDate() + (zoom === 'days' ? 1 : 7))
        } else {
          end.setDate(1)
          end.setMonth(end.getMonth() + (zoom === 'quarters' ? 3 : 1))
        }

        const firstDay = calendarDay(start)
        const nextDay = calendarDay(end)
        if (markerDay < firstDay || markerDay >= nextDay) continue

        const fraction =
          zoom === 'days' ? 0.5 : (markerDay - firstDay) / (nextDay - firstDay)
        const bounds = cell.getBoundingClientRect()
        const left = bounds.left - areaBounds.left + bounds.width * fraction

        if (left < 0 || left >= areaBounds.width) return []

        return [
          {
            id: marker.id,
            label: marker.label,
            cell,
            percent: fraction * 100,
            left,
          },
        ]
      }

      return []
    })

    const [goLive, today] = positions
    if (goLive && today && Math.abs(goLive.left - today.left) < 64) {
      goLive.labelRow = 'top'
      today.labelRow = 'bottom'
    }
    positionedMarkers.value = positions
  }

  function scheduleMeasure() {
    cancelAnimationFrame(frame)
    frame = requestAnimationFrame(() => {
      measure()
      // Read the label bounds after Vue updates the teleported marker labels.
      void nextTick(() => {
        if (chartViewport?.isConnected) layoutHeaderLabels(chartViewport)
      })
    })
  }

  const observer = new MutationObserver(scheduleMeasure)
  observer.observe(panel, {
    childList: true,
    subtree: true,
    characterData: true,
    attributes: true,
    attributeFilter: ['class'],
  })
  const resizeObserver = new ResizeObserver(scheduleMeasure)
  resizeObserver.observe(panel)
  panel.addEventListener('scroll', scheduleMeasure, true)
  scheduleMeasure()

  onCleanup(() => {
    cancelAnimationFrame(frame)
    chartViewport = null
    observer.disconnect()
    resizeObserver.disconnect()
    panel.removeEventListener('scroll', scheduleMeasure, true)
  })
})

watchEffect(() => {
  const unscheduled = taskRows.value.filter(
    (task) => task.type === 'undated',
  ).length
  unscheduledState.value.total = taskRows.value.length
  unscheduledState.value.unscheduled = unscheduled
  if (unscheduled === 0) unscheduledState.value.highlighted = false
})
const rowHeight = 35
const headerHeight = 60
const ganttApi = shallowRef<IApi>()
type GanttState = ReturnType<IApi['getState']>
const chartRows = shallowRef<GanttState['_tasks']>([])
const chartArea = shallowRef<GanttState['area']>()
const chartScale = shallowRef<GanttState['_scales']>()

function initGantt(api: IApi) {
  ganttApi.value = api
}

watch(ganttApi, (api, _previous, onCleanup) => {
  if (!api) return
  const state = api.getReactiveState()
  const unsubscribeRows = state._tasks.subscribe((rows) => {
    chartRows.value = rows
  })
  const unsubscribeArea = state.area.subscribe((area) => {
    chartArea.value = area
  })
  const unsubscribeScale = state._scales?.subscribe((scale) => {
    chartScale.value = scale
  })
  onCleanup(() => {
    unsubscribeRows()
    unsubscribeArea()
    unsubscribeScale?.()
  })
})

const positionedBaselines = computed(() => {
  const area = chartArea.value
  const scale = chartScale.value
  const cellWidth = ganttApi.value?.getState().cellWidth
  if (!area || !scale || !cellWidth) return []

  const dateX = (date: Date) =>
    Math.round(scale.diff(date, scale.start, scale.lengthUnit) * cellWidth)

  // Follow the same visible rows and date scale as SVAR's task bars.
  return chartRows.value.slice(area.start, area.end).flatMap((task, index) => {
    const baseline: (typeof ganttTasks.value)[number]['baseline'] = task.baseline
    if (!baseline) return []

    const left = dateX(baseline.start)
    return [
      {
        id: task.id,
        left,
        top: (area.start + index + 1) * rowHeight - 6,
        width: baseline.end ? Math.max(1, dateX(baseline.end) - left) : undefined,
      },
    ]
  })
})

const ganttTaskTypes = [
  { id: 'task', label: 'Task' },
  { id: 'summary', label: 'Summary' },
  { id: 'milestone', label: 'Milestone' },
  { id: 'undated', label: 'No dates' },
]
type GanttLinkType = 'e2s'

const dependencyTypes = new Map<string, GanttLinkType>([['FS', 'e2s']])

const ganttLinks = computed(() => {
  const scheduledTaskIds = new Map(
    visibleGanttTasks.value
      .filter((task) => task.type !== 'undated')
      .map((task) => [String(task.id), task.id] as const),
  )

  return props.tasks.flatMap((task) => {
    if (task.task_id == null) return []

    const target = scheduledTaskIds.get(String(task.task_id))
    if (target === undefined) return []

    return (task.predecessors ?? []).flatMap((predecessor) => {
      if (predecessor.task_id == null) return []

      const source = scheduledTaskIds.get(
        String(predecessor.task_id),
      )
      if (source === undefined || source === target) return []

      const dependencyType = predecessor.dependency_type?.trim().toUpperCase()
      const type = dependencyTypes.get(dependencyType || 'FS')
      if (type === undefined) return []

      return [{ source, target, type }]
    })
  })
})

// Use the original calendar dates so placeholder bars never produce fake T dates.
function formatTDate(value: unknown): string {
  const date = typeof value === 'string' ? targetDate(value.slice(0, 10)) : null
  return date ? tDayLabel(date, goLiveTarget.value) : '\u2014'
}

const ganttScales = computed(() => {
  const scales = buildTMinusScales(props.zoom, goLiveTarget.value)
  const datesEnd = timelineLabelRoom.value?.datesEnd
  if (!datesEnd) return scales

  // Keep calendar and countdown captions out of the space reserved for titles.
  return scales.map((scale) => {
    const format = scale.format
    if (typeof format !== 'function') return scale
    const css = scale.css
    return {
      ...scale,
      format: (date: Date, next?: Date) =>
        date < datesEnd ? format(date, next) : '',
      // Padding cells still have their normal width but cannot host marker labels.
      css: css
        ? (date: Date) =>
            date < datesEnd ? css(date) : `${css(date)} gantt-label-padding`
        : undefined,
    }
  })
})

const ganttCellWidth = computed(() => {
  switch (props.zoom) {
    case 'days':
      return 40
    case 'weeks':
      return 140
    case 'months':
      return 280
    case 'quarters':
      return 420
    default:
      return 40
  }
})

// Advance by calendar units so label space follows the active zoom across DST and month ends.
function addTimelineCells(date: Date, zoom: string, cells: number) {
  const result = new Date(date)
  if (zoom === 'days' || zoom === 'weeks') {
    result.setDate(result.getDate() + cells * (zoom === 'weeks' ? 7 : 1))
  } else {
    const day = result.getDate()
    result.setDate(1)
    result.setMonth(result.getMonth() + cells * (zoom === 'quarters' ? 3 : 1))
    const monthEnd = new Date(result.getFullYear(), result.getMonth() + 1, 0)
    result.setDate(Math.min(day, monthEnd.getDate()))
  }
  return result
}

const baselineBounds = computed(() => {
  let earliest = Infinity
  let latest = -Infinity
  for (const { baseline } of visibleGanttTasks.value) {
    if (!baseline) continue
    earliest = Math.min(earliest, baseline.start.getTime())
    latest = Math.max(latest, (baseline.end ?? baseline.start).getTime())
  }
  if (!Number.isFinite(earliest)) return undefined
  return {
    start: addTimelineCells(new Date(earliest), props.zoom, -1),
    end: addTimelineCells(new Date(latest), props.zoom, 1),
  }
})

const ganttEnd = computed(() => {
  const baselineEnd = baselineBounds.value?.end
  const labelEnd = timelineLabelRoom.value?.end
  return baselineEnd && (!labelEnd || baselineEnd > labelEnd)
    ? baselineEnd
    : labelEnd
})

// Measure all scheduled titles, including rows outside the rendered viewport.
function getTimelineLabelRoom(
  tasks: typeof ganttTasks.value,
  zoom: string,
  cellWidth: number,
  context: CanvasRenderingContext2D,
  baselineEnd?: Date,
) {
  let latestTaskEnd = -Infinity
  let latestLabelEnd = -Infinity
  for (const task of tasks) {
    const end = task.type === 'milestone' ? task.start : task.end
    if (
      task.type === 'undated' ||
      !(end instanceof Date) ||
      !Number.isFinite(end.getTime())
    ) {
      continue
    }
    latestTaskEnd = Math.max(latestTaskEnd, end.getTime())

    if (task.type === 'summary' || !task.text) continue
    // Include the label gap, padding, and the part of a milestone right of its date.
    const width = context.measureText(task.text).width + 12
    const milestoneWidth = task.type === 'milestone' ? rowHeight / 2 : 0
    const cells = Math.ceil((width + milestoneWidth) / cellWidth)
    latestLabelEnd = Math.max(
      latestLabelEnd,
      addTimelineCells(end, zoom, cells).getTime(),
    )
  }

  if (!Number.isFinite(latestTaskEnd)) return undefined
  // SVAR already pads its automatic range by one cell after the latest task.
  const taskDatesEnd = addTimelineCells(new Date(latestTaskEnd), zoom, 1)
  const datesEnd =
    baselineEnd && baselineEnd > taskDatesEnd ? baselineEnd : taskDatesEnd
  if (latestLabelEnd <= datesEnd.getTime()) return undefined
  return { end: new Date(latestLabelEnd), datesEnd }
}

// Measure with the chart theme's font and recalculate once web fonts have loaded.
watch(
  [timelineArea, ganttTasks, () => props.zoom, ganttCellWidth, baselineBounds],
  ([area, tasks, zoom, cellWidth, bounds], _previous, onCleanup) => {
    if (!area) {
      timelineLabelRoom.value = undefined
      return
    }

    const context = document.createElement('canvas').getContext('2d')
    if (!context) return
    const styles = getComputedStyle(area)
    context.font =
      styles.getPropertyValue('--wx-gantt-bar-font').trim() ||
      `${styles.fontWeight} ${styles.fontSize} ${styles.fontFamily}`

    let active = true
    // Avoid resetting SVAR's scale when the measured date bounds are unchanged.
    const updateLabelRoom = () => {
      const room = getTimelineLabelRoom(tasks, zoom, cellWidth, context, bounds?.end)
      if (
        room?.end.getTime() !== timelineLabelRoom.value?.end.getTime() ||
        room?.datesEnd.getTime() !== timelineLabelRoom.value?.datesEnd.getTime()
      ) {
        timelineLabelRoom.value = room
      }
    }

    updateLabelRoom()
    void document.fonts.ready.then(() => {
      if (active) updateLabelRoom()
    })
    onCleanup(() => {
      active = false
    })
  },
  { flush: 'post' },
)

const plannedDateFormatter = new Intl.DateTimeFormat('en-US', {
  month: 'short',
  day: 'numeric',
})

function formatPlannedDate(value: unknown): string {
  if (value instanceof Date) {
    return Number.isNaN(value.getTime())
      ? '—'
      : plannedDateFormatter.format(value)
  }

  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value ?? ''))
  if (!match) return '—'

  const [, year, month, day] = match
  return plannedDateFormatter.format(
    new Date(Number(year), Number(month) - 1, Number(day)),
  )
}

const ganttColumns: IColumnConfig[] = [
  { id: 'issue_key', header: 'Key', width: 90 },
  {
    id: 'text',
    header: { text: 'Task Name', cell: ganttTaskNameHeaderCell },
    width: 240,
    cell: ganttTaskNameCell,
  },
  { id: 'team', header: 'Team', width: 100 },
  {
    id: 't_start',
    header: 'T-Start',
    template: (_value, row) => {
      const target = goLiveTarget.value
      return row.start && target ? tDayLabel(row.start, target) : '—'
    },
  },
  {
    id: 't_finish',
    header: 'T-Finish',
    template: (_value, row) => {
      const target = goLiveTarget.value
      return row.end && target ? tDayLabel(row.end, target) : '—'
    },
  },
  {
    id: 'planned_end',
    header: 'Finish',
    template: (_value, row) => formatPlannedDate(row.end),
  },
  { id: 'days_left', header: 'Days Left', width: 160 },
  { id: 'task_status', header: 'Status', width: 120, cell: taskStatusCell },
]
</script>

<template>
  <section
    class="gantt-panel"
    aria-label="Project task grid and timeline"
    :aria-busy="loading"
    ref="ganttPanel"
  >
    <UniLoading v-if="loading" label="Loading project tasks" />
    <template v-else>
      <ClientOnly v-if="visibleGanttTasks.length">
        <WillowDark :fonts="false" class="gantt-chart">
          <Gantt
            :key="`${selectedProjectId ?? 'no-project'}-${zoom}-${epicExpansionState ? 'expanded' : 'collapsed'}`"
            :tasks="visibleGanttTasks"
            :task-template="GanttTaskBarStyling"
            :columns="ganttColumns"
            :links="ganttLinks"
            display-mode="all"
            :task-types="ganttTaskTypes"
            :cell-height="rowHeight"
            :scale-height="headerHeight / 2"
            :scales="ganttScales"
            :init="initGantt"
            :start="baselineBounds?.start"
            :end="ganttEnd"
            :cell-width="ganttCellWidth"
          />
        </WillowDark>
        <Teleport v-if="timelineArea" :to="timelineArea">
          <div
            v-for="baseline in positionedBaselines"
            :key="baseline.id"
            class="gantt-baseline"
            :class="{ 'gantt-baseline-milestone': baseline.width === undefined }"
            :style="{
              left: `${baseline.left}px`,
              top: `${baseline.top}px`,
              width: baseline.width === undefined ? undefined : `${baseline.width}px`,
            }"
            aria-hidden="true"
          />
          <div
            v-for="marker in positionedMarkers"
            :key="marker.id"
            class="gantt-date-line"
            :class="`gantt-date-${marker.id}`"
            :style="{ left: `${marker.left}px` }"
            aria-hidden="true"
          />
        </Teleport>

        <Teleport
          v-for="marker in positionedMarkers"
          :key="marker.id"
          :to="marker.cell"
        >
          <span
            class="gantt-date-label"
            :class="[
              `gantt-date-${marker.id}`,
              marker.labelRow && `gantt-date-label-${marker.labelRow}`,
            ]"
            :style="{ left: `${marker.percent}%` }"
          >
            {{ marker.label }}
          </span>
        </Teleport>
      </ClientOnly>
      <p v-else class="gantt-note">
        {{ emptyMessage }}
      </p>
      <div v-if="ganttTasks.length" class="gantt-bottom-space" aria-hidden="true" />
    </template>
  </section>
  <p v-if="!loading && unscheduledTaskCount" class="gantt-note" role="status">
    {{ unscheduledTaskCount }} task(s) without valid start and finish dates have
    an empty timeline row.
  </p>
</template>

<style scoped>
/* Frame the task grid and timeline inside a fixed-height panel. */
.gantt-panel {
  --gantt-today-color: #3da5ff;
  --gantt-go-live-color: #f5c75e;
  height: 635px;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
}

/* Match the grid and timeline to the All Projects card palette. */
.gantt-panel :deep(.wx-willow-dark-theme) {
  --wx-background: #0c1f33;
  --wx-background-alt: #132e48;
  --wx-background-hover: #1b3b56;
  --wx-color-font: #f3f6ff;
  --wx-color-font-alt: #99b6d6;
  --wx-border: 1px solid #294760;

  --wx-gantt-border: var(--wx-border);
  --wx-gantt-border-color: #294760;
  --wx-gantt-select-color: #21435f;
  --wx-grid-header-font-color: var(--wx-color-font);
  --wx-grid-body-font-color: var(--wx-color-font);
  --wx-grid-body-row-border: var(--wx-border);
  --wx-grid-body-cell-border: 1px solid rgba(148, 178, 204, 0.08);
  --wx-timescale-font-color: var(--wx-color-font);
  --wx-timescale-border: var(--wx-border);

  /* Use bright cyan tasks and mint summaries with dark, readable labels. */
  --wx-gantt-task-color: #62d5ff;
  --wx-gantt-task-fill-color: #28b4ed;
  --wx-gantt-task-border-color: #b5efff;
  --wx-gantt-task-border: 1px solid #b5efff;
  --wx-gantt-summary-color: #9aa4af;
  --wx-gantt-summary-fill-color: #9aa4af;
  --wx-gantt-summary-border-color: #c5ccd4;
  --wx-gantt-summary-border: 1px solid #c5ccd4;
  --wx-gantt-summary-font-color: transparent;
  --wx-gantt-summary-font-color: #062c24;
  --wx-gantt-link-color: #89a9c8;
  --wx-gantt-milestone-color: #f5c75e;
}

/* Keep the existing position and height of dated Epic bars. */
.gantt-panel :deep(.wx-summary) {
  height: 14px !important;
  min-height: 14px;
  margin-top: 8.5px;
  box-sizing: border-box;
  border-radius: 2px;
  box-shadow: none;
  transform: none;
}

.gantt-panel :deep(.wx-summary .wx-content) {
  display: none;
}

/* Keep the task wrapper open so the label can extend beyond the bar. */
.gantt-panel :deep(.wx-bar.wx-task:has(.gantt-timeline-label)) {
  --gantt-task-bar-clip: inset(3px 6px round 3px);
  background-color: transparent;
  border: 0;
}

/* Draw the bar face at its original inset without clipping the label. */
.gantt-panel :deep(.wx-bar.wx-task:has(.gantt-timeline-label)::before) {
  position: absolute;
  inset: 0;
  background-color: var(--wx-gantt-task-color);
  clip-path: var(--gantt-task-bar-clip);
  content: '';
}

/* Clip the progress fill to the same outline as the bar face. */
.gantt-panel
  :deep(.wx-bar.wx-task:has(.gantt-timeline-label) .wx-progress-wrapper) {
  clip-path: var(--gantt-task-bar-clip);
}

/* Keep the existing padding for dated Epic bars. */
.gantt-panel :deep(.wx-bar.wx-summary:not(.wx-undated):not(.undated)) {
  clip-path: polygon(
    6px 0,
    calc(100% - 6px) 0,
    calc(100% - 6px) 100%,
    calc(100% - 13px) 55%,
    13px 55%,
    6px 100%
  );
}

/* Give undated Epics the same slim, gray appearance. */
.gantt-panel :deep(.wx-bar.undated:has([data-epic-bar])) {
  height: 9px !important;
  min-height: 9px;
  margin-top: 11px;
  box-sizing: border-box;
  border-radius: 2px;
  box-shadow: none;
  transform: none;
  clip-path: inset(0 6px round 3px);
  background-color: #9aa4af;
  border-color: #c5ccd4;
}

.gantt-panel :deep(.wx-bar.undated:has([data-epic-bar]) .wx-progress-percent) {
  background-color: #9aa4af;
}

/* Separate the task column headings from the darker table rows. */
.gantt-panel :deep(.wx-table .wx-header .wx-cell) {
  background: var(--wx-background-alt);
  color: var(--wx-grid-header-font-color);
  border-right-color: var(--wx-gantt-border-color);
}

/* Give the timeline header the same visual weight as the table headings. */
.gantt-panel :deep(.wx-scale) {
  background: var(--wx-background-alt);
  border-bottom: var(--wx-border);
}

/* Distinguish the countdown labels from the calendar dates above them. */
.gantt-panel :deep(.wx-scale .wx-row:last-child) {
  background: var(--wx-background);
}

/* Share the timeline background with labels that cover dependency lines. */
.gantt-panel :deep(.wx-chart) {
  --gantt-timeline-background: #0a1c2f;
  background-color: var(--gantt-timeline-background);
}

/* Keep dependency lines below the task and milestone labels. */
.gantt-panel :deep(.wx-area .wx-links) {
  z-index: 0;
}

.gantt-baseline {
  position: absolute;
  height: 5px;
  background-color: #a984e8;
  clip-path: inset(0 min(6px, 20%) round 2px);
  pointer-events: none;
}

.gantt-baseline-milestone {
  width: 7px;
  height: 7px;
  border-radius: 1px;
  clip-path: none;
  transform: translate(-50%, -35%) rotate(45deg);
}

/* Make predecessor lines thinner. */
.gantt-panel :deep(.wx-area .wx-links :is(path, polyline, line)) {
  stroke-width: 1.3px;
}

/* Add subtle alternating table rows to help readers follow task details. */
.gantt-panel
  :deep(.wx-table .wx-body .wx-row:nth-child(even):not(.wx-selected)) {
  background-color: #10253b;
}

.gantt-panel
  :deep(.wx-table .wx-body .wx-row:has(.gantt-epic-name):not(.wx-selected)) {
  background-color: var(--wx-background);
}

/* Keep child/task rows lighter and reserve the darker tone for epics. */
.gantt-panel
  :deep(
    .wx-table .wx-body .wx-row:not(:has(.gantt-epic-name)):not(.wx-selected)
  ) {
  background-color: #10253b;
}

.gantt-panel :deep(.gantt-epic-name) {
  display: flex;
  min-width: 0;
  align-items: baseline;
  gap: 8px;
}

.gantt-panel :deep(.gantt-epic-title) {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.gantt-panel :deep(.gantt-epic-completion) {
  flex-shrink: 0;
  color: var(--wx-color-font-alt);
  white-space: nowrap;
}

.gantt-panel
  :deep(.wx-table .wx-body .wx-row:has(.gantt-unscheduled-highlight)) {
  background-color: rgba(165, 33, 33, 0.45) !important;
  box-shadow: inset 3px 0 0 #ff6b78;
}

.gantt-panel
  :deep(.wx-table .wx-body .wx-row:has(.gantt-unscheduled-highlight) .wx-cell) {
  color: #ffe8e8;
}

.gantt-panel :deep(.wx-toggle-icon[data-action='open-task']::before) {
  display: inline-block;
  width: 0;
  height: 0;
  border-block: 4px solid transparent;
  border-left: 5px solid currentColor;
  content: '';
}

.gantt-panel :deep(.wx-toggle-icon[data-action='open-task']) {
  display: inline-flex;
  width: 16px;
  height: 18px;
  align-items: center;
  justify-content: center;
  margin: 0 4px 0 0;
  vertical-align: middle;
  line-height: 1;
}

.gantt-panel :deep(.wx-toggle-icon.wxi-menu-down::before) {
  transform: rotate(90deg);
}

/* Highlight the table row under the pointer without masking selected rows. */
.gantt-panel :deep(.wx-table .wx-body .wx-row:hover:not(.wx-selected)) {
  background-color: var(--wx-background-hover);
}

/* Make the inner SVAR chart fill the available panel space. */
.gantt-panel :deep(.wx-gantt) {
  width: 100%;
  height: 100%;
}

/* Set timeline header text color and remove vertical cell dividers. */
.gantt-panel :deep(.wx-scale .wx-cell) {
  color: var(--wx-timescale-font-color);
  /* Hide the vertical lines in the gantt chart header. */
  border-left: 0 !important;
  border-right: 0 !important;
}

.gantt-panel :deep(.wx-scale .wx-cell > span) {
  translate: var(--gantt-header-shift, none);
}

/* Let countdown tick labels extend beyond their timeline header cells. */
.gantt-panel :deep(.wx-scale .tday-tick) {
  position: relative;
  overflow: visible;
  z-index: 1;
}

/* Place regular T-date labels at the start of their scale cell. */
.gantt-panel :deep(.wx-scale .tday-tick > span:not(.gantt-date-label)) {
  position: absolute;
  left: 0;
  right: auto;
  transform: translateX(-50%);
  white-space: nowrap;
}

.gantt-panel :deep(.wx-scale [data-gantt-tick-overlap]) {
  visibility: hidden;
}

.gantt-panel :deep(.wx-bar:has([data-task-status='open'])) {
  --task-bar-color: v-bind("UniColors['Uni-Open']");
}

.gantt-panel :deep(.wx-bar:has([data-task-status='in-progress'])) {
  --task-bar-color: v-bind("UniColors['Uni-In-Progress']");
}

.gantt-panel :deep(.wx-bar:has([data-task-status='completed'])) {
  --task-bar-color: v-bind("UniColors['Uni-Completed']");
}

.gantt-panel :deep(.wx-bar:has([data-task-status='blocked'])) {
  --task-bar-color: v-bind("UniColors['Uni-Blocked']");
}

.gantt-panel :deep(.wx-bar:has([data-task-status='cancelled'])) {
  --task-bar-color: v-bind("UniColors['Uni-Cancelled']");
}

.gantt-panel :deep(.wx-bar.wx-task:has([data-task-status])) {
  --wx-gantt-task-color: var(--task-bar-color, #9e9e9e);
  --wx-gantt-task-fill-color: var(--task-bar-color, #9e9e9e);
  --wx-gantt-task-border: 1px solid var(--task-bar-color, #9e9e9e);
  --wx-gantt-task-font-color: #0c1f33;
}

.gantt-panel
  :deep(.wx-bar.wx-task:has([data-task-status]) .wx-progress-percent) {
  background-color: var(--task-bar-color, #9e9e9e);
}

.gantt-panel :deep(.wx-bar.wx-milestone) {
  --wx-gantt-milestone-color: var(--task-bar-color, #9e9e9e);
}

.gantt-panel :deep(.wx-bar.wx-milestone > .wx-content) {
  box-sizing: border-box;
  background-color: transparent;
  border: 4px solid var(--wx-gantt-milestone-color);
}

.gantt-panel :deep(.wx-bar.undated) {
  visibility: hidden;
}

/* Size the Willow theme wrapper to fill the chart panel. */
.gantt-chart {
  display: block;
  width: 100%;
  height: calc(100% - 35px)
}

.gantt-bottom-space {
  height: 35px;
  box-sizing: border-box;
  background: #0a1c2f;
}

/* Style the empty-task message and the note about tasks without dates. */
.gantt-note {
  margin: 0;
  padding: 12px 16px;
  color: #99b6d6;
  font-size: 14px;
}

.gantt-date-today {
  color: var(--gantt-today-color);
}

.gantt-date-go-live {
  color: var(--gantt-go-live-color);
}

.gantt-date-line {
  position: absolute;
  inset-block: 0;
  z-index: 3;
  border-inline-start: 2px solid currentColor;
  transform: translateX(-50%);
  pointer-events: none;
}

.gantt-date-line.gantt-date-go-live {
  border-inline-start-style: dashed;
}

/* Let marker labels draw above regular ticks in nearby cells. */
.gantt-panel :deep(.t-marker-cell:has(> .gantt-date-label)) {
  z-index: 2;
}

.gantt-panel :deep(.t-marker-cell > .gantt-date-label) {
  position: absolute;
  right: auto;
  z-index: 2;
  transform: translateX(-50%);
  padding-inline: 4px;
  background: var(--wx-background-alt);
  font-weight: 600;
  line-height: 15px;
  white-space: nowrap;
  pointer-events: none;
}

.gantt-panel :deep(.t-marker-cell > .gantt-date-label-top) {
  top: 0;
}

.gantt-panel :deep(.t-marker-cell > .gantt-date-label-bottom) {
  bottom: 0;
}
</style>
