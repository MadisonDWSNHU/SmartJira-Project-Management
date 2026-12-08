<script setup lang="ts">
import { computed } from 'vue'
import UniViewTasksIcon from '~/components/Universal/Uni-View-Tasks-Icon.vue'
import {
  getTaskStatusMeta,
  type TaskStatus,
} from '~/utils/TasksPage/taskStatus'

type HighlightableTaskStatus = Extract<
  TaskStatus,
  'in_progress' | 'open' | 'blocked'
>

const props = defineProps<{
  projectId: number
  status: HighlightableTaskStatus
  disabled?: boolean
}>()

const statusLabel = computed(() =>
  getTaskStatusMeta(props.status).label.toLowerCase(),
)

const taskLink = computed(() => ({
  path: '/tasks',
  query: {
    project_id: String(props.projectId),
    highlight_status: props.status,
  },
}))
</script>

<template>
  <UniViewTasksIcon
    :to="taskLink"
    :ariaLabel="`View ${statusLabel} tasks highlighted on the tasks page`"
    :disabled="disabled"
    class="full-tasks-view"
  >
    View tasks
  </UniViewTasksIcon>
</template>

<style scoped>
.full-tasks-view {
  margin-left: auto;
}
</style>
