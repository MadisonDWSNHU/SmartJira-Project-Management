<script setup lang="ts">
import { computed } from 'vue'
import { getTaskStatus } from '~/utils/TChartPage/taskStatus'

type CellAction = {
  action?: any
  data?: Record<string, any>
}

const props = defineProps<{
  api: any
  row: Record<string, any>
  column: any
  onaction: (event: CellAction) => void
}>()

const status = computed(() => getTaskStatus(props.row.task_status))

</script>

<template>
  <span v-if="status" class="status-pill" :style="{
    color: status.color,
    backgroundColor: `${status.color}22`,
    borderColor: `${status.color}66`,
  }">
    {{ status.label }}
  </span>
  <span v-else class="status-empty">—</span>
</template>

<style scoped>
.status-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  padding: 3px 8px;
  border: 1px solid;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
}

.status-empty {
  color: #9e9e9e;
}
</style>
