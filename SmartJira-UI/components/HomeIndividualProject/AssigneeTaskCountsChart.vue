<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, useId } from 'vue'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import type { AssigneeTaskMetrics, TaskListResponse } from '~/services/tasks'
import { isExcludedAssignee } from '~/utils/Projects/assigneeProjects'

const componentId = useId()
const props = defineProps<{
  tasks: TaskListResponse | null
  loading: boolean
}>()
const emit = defineEmits<{ (event: 'retry'): void }>()

type TaskCountField = keyof Pick<
  AssigneeTaskMetrics,
  | 'open_tasks'
  | 'in_progress_tasks'
  | 'blocked_tasks'
  | 'completed_tasks'
>

const statuses: {
  label: string
  field: TaskCountField
  color: string
}[] = [
  { label: 'Open', field: 'open_tasks', color: '#facc15' },
  { label: 'In progress', field: 'in_progress_tasks', color: '#2da9fa' },
  { label: 'Blocked', field: 'blocked_tasks', color: '#ff6b78' },
  { label: 'Completed', field: 'completed_tasks', color: '#68e9b0' },
]
const assignees = computed(() => {
  const rows = Object.entries(props.tasks ? props.tasks.assignee_metrics : {})
    .filter(([name]) => !isExcludedAssignee(name))
    .map(([name, metrics]) => {
      const segments = statuses.map((status) => ({
        ...status,
        count: metrics[status.field],
      }))

      return {
        name,
        isUnassigned: name.trim().toLowerCase() === 'unassigned',
        segments,
        visibleSegments: segments.filter((segment) => segment.count > 0),
        total: segments.reduce((sum, segment) => sum + segment.count, 0),
      }
    })
    .sort(
      (a, b) =>
        Number(a.isUnassigned) - Number(b.isUnassigned) ||
        b.total - a.total ||
        a.name.localeCompare(b.name),
    )

  const maxTotal = rows.reduce((max, row) => Math.max(max, row.total), 1)
  return rows.map((row) => ({
    ...row,
    widthPercent: (row.total / maxTotal) * 100,
  }))
})
const description = (assignee: (typeof assignees.value)[number]) =>
  `${assignee.name}: ${assignee.total} total tasks. ${assignee.segments.map((segment) => `${segment.count} ${segment.label.toLowerCase()}`).join(', ')}.`
</script>

<template>
  <section
    class="assignee-counts"
    :aria-labelledby="`${componentId}-title`"
    :aria-busy="loading"
  >
    <h3 :id="`${componentId}-title`">Assignees Task Counts</h3>
    <ul class="status-key" aria-label="Task status colors">
      <li v-for="status in statuses" :key="status.field">
        <i :style="{ backgroundColor: status.color }" aria-hidden="true" />{{
          status.label
        }}
      </li>
    </ul>
    <div v-if="loading" class="chart-message">
      <UniLoading size="28" label="Loading assignee task counts" />
    </div>
    <div v-else-if="!tasks" class="chart-message">
      <UniErrorRetry
        message="Assignee task counts unavailable."
        @retry="emit('retry')"
      />
    </div>
    <p v-else-if="!assignees.length" class="chart-message">
      No assignee task counts to display.
    </p>
    <div
      v-else
      class="assignee-scroll"
      tabindex="0"
      role="region"
      aria-label="Scrollable assignee task counts"
    >
      <ul class="assignee-bars">
        <li
          v-for="assignee in assignees"
          :key="assignee.name"
          :aria-label="description(assignee)"
        >
          <div class="assignee-label">
            <span :class="{ unassigned: assignee.isUnassigned }">
              {{ assignee.name }}
            </span>
            <UniTooltip :text="`${assignee.total} total tasks`">
              <template #activator="{ props: tooltipProps }">
                <strong v-bind="tooltipProps" tabindex="0">{{
                  assignee.total
                }}</strong>
              </template>
            </UniTooltip>
          </div>
          <div
            class="bar-track"
            :style="{
              width: `${assignee.widthPercent}%`,
              '--segment-count': assignee.visibleSegments.length,
            }"
          >
            <span
              v-for="segment in assignee.visibleSegments"
              :key="segment.field"
              class="bar-segment"
              :style="{
                flexGrow: segment.count,
                backgroundColor: segment.color,
              }"
              :aria-label="`${segment.count} ${segment.label.toLowerCase()} tasks`"
            >
              <span class="bar-segment-count">{{ segment.count }}</span>
            </span>
          </div>
        </li>
      </ul>
    </div>
  </section>
</template>

<style scoped>
.assignee-counts {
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

.assignee-counts h3 {
  margin: 0;
  font-size: 17px;
}

.status-key {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  list-style: none;
  margin: 16px 0;
  padding: 0;
  color: #c7dcef;
  font-size: 14px;
}

.status-key li {
  display: flex;
  align-items: center;
  gap: 6px;
}

.status-key i {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.assignee-scroll {
  max-height: 270px;
  overflow-y: auto;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #365b78 #0a1c2f;
}

.assignee-scroll:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: 3px;
  border-radius: 4px;
}

.assignee-bars {
  display: grid;
  gap: 18px;
  margin: 0;
  padding: 2px 10px 6px 0;
  list-style: none;
}

.assignee-label {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 8px;
  font-size: 14px;
}

.assignee-label span {
  overflow-wrap: anywhere;
}

.assignee-label .unassigned {
  color: #facc15;
  font-weight: 600;
}

.assignee-label strong {
  font-variant-numeric: tabular-nums;
}

.bar-track {
  --segment-min-width: 28px;
  min-width: min(100%, calc(var(--segment-count) * var(--segment-min-width)));
  display: flex;
  height: 32px;
  overflow: hidden;
  border-radius: 5px;
  background: rgba(160, 191, 223, 0.08);
}

.bar-segment {
  display: flex;
  flex-basis: 0;
  align-items: center;
  justify-content: center;
  min-width: min(var(--segment-min-width), calc(100% / var(--segment-count)));
  color: #071a2b;
  font-size: 14px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.bar-segment-count {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bar-segment + .bar-segment {
  box-shadow: inset 2px 0 #0c1f33;
}

.chart-message {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 220px;
  color: #a0bfdf;
  font-size: 14px;
  text-align: center;
}
</style>
