<script setup lang="ts">
const unscheduledState = useState('t-minus-unscheduled-state', () => ({
  total: 0,
  unscheduled: 0,
  highlighted: false,
}))

defineProps<{
  row: {
    text?: string
    epic_completion?: string | null
    issue_type?: string | null
    type?: string
  }
}>()
</script>

<template>
  <span
    v-if="unscheduledState.highlighted && row.type === 'undated'"
    class="gantt-unscheduled-highlight"
    aria-hidden="true"
  />
  <span v-if="row.epic_completion != null" class="gantt-epic-name">
    <strong class="gantt-epic-title" :title="row.text">{{ row.text }}</strong>
    <span class="gantt-epic-completion">{{ row.epic_completion }} done</span>
  </span>
  <template v-else>
    <span
      v-if="row.issue_type?.trim().toLowerCase() === 'milestone'"
      class="gantt-milestone-icon"
      role="img"
      aria-label="Milestone"
    />
    {{ row.text }}
  </template>
</template>

<style scoped>
.gantt-milestone-icon {
  display: inline-block;
  width: 0.55em;
  height: 0.55em;
  margin-inline: 0.12em 0.5em;
  vertical-align: 0.08em;
  background: currentColor;
  transform: rotate(45deg);
}
</style>
