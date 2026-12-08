<script setup lang="ts">
import type { GanttTaskStatusFilter } from '~/utils/TChartPage/tMinusGantt'

const selectedTaskFilter = defineModel<GanttTaskStatusFilter>({ required: true })

const taskFilterOptions: { title: string; value: GanttTaskStatusFilter }[] = [
  { title: 'All', value: 'all' },
  { title: 'Late', value: 'late' },
  { title: 'At Risk', value: 'at_risk' },
  { title: 'Open', value: 'open' },
  { title: 'In Progress', value: 'in_progress' },
  { title: 'Dependency Conflicts', value: 'dependency_conflicts' },
  { title: 'Completed', value: 'completed' },
]
</script>

<template>
  <v-select
    v-model="selectedTaskFilter"
    :items="taskFilterOptions"
    label="Filter tasks"
    aria-label="Filter tasks by status"
    variant="outlined"
    density="compact"
    hide-details
    theme="dark"
    class="task-select"
  />
</template>

<style scoped>
/* Size the task-status filter and keep it within the toolbar's width. */
.task-select {
  flex: 0 1 280px;
  width: 280px;
  min-width: 0;
  max-width: 100%;
  color: #eef7ff;
}

/* Set the text size of the task filter's field label. */
.task-select :deep(.v-field-label) {
  font-size: 16px;
}
</style>
