<script setup lang="ts">
import { computed } from 'vue'
import type { ITask } from '@svar-ui/vue-gantt'
import { getTaskStatus } from '~/utils/TChartPage/taskStatus'

const props = defineProps<{
  data: ITask & {
    task_status?: string | null
    issue_type?: string | null
  }
}>()

const isEpic = computed(
  () => props.data.issue_type?.trim().toLowerCase() === 'epic',
)

const status = computed(() => getTaskStatus(props.data.task_status))
</script>

<template>
  <span v-if="isEpic" data-epic-bar aria-hidden="true"></span>
  <span
    v-else
    class="gantt-timeline-label"
    :data-task-status="status?.key"
    :title="data.text"
  >
    {{ data.text }}
  </span>
</template>

<style scoped>
/* Place the label after its bar or diamond and mask dependency lines beneath it. */
.gantt-timeline-label {
  position: absolute;
  top: 50%;
  left: 100%;
  z-index: 2;
  margin-inline-start: 4px;
  padding-inline: 2px;
  transform: translateY(-50%);
  color: var(--wx-color-font);
  background-color: var(--gantt-timeline-background);
  line-height: normal;
  white-space: nowrap;
  pointer-events: none;
}
</style>
