<script setup lang="ts">
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'

const unscheduledState = useState('t-minus-unscheduled-state', () => ({
  total: 0,
  unscheduled: 0,
  highlighted: false,
}))

const epicExpansionState = useState('t-minus-epics-expanded', () => true)

const tooltipText = computed(() =>
  unscheduledState.value.total > 0 &&
  unscheduledState.value.unscheduled === unscheduledState.value.total
    ? 'All tasks are unscheduled'
    : 'Some tasks are unscheduled, click on this icon to highlight unscheduled tasks',
)

function toggleUnscheduledHighlight() {
  unscheduledState.value.highlighted = !unscheduledState.value.highlighted
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    toggleUnscheduledHighlight()
  }
}

function toggleAllEpics() {
  epicExpansionState.value = !epicExpansionState.value
}

function handleEpicKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    toggleAllEpics()
  }
}
</script>

<template>
  <div class="gantt-task-name-header">
    <span
      class="gantt-collapse-all"
      role="button"
      tabindex="0"
      :aria-label="
        epicExpansionState ? 'Collapse all epics' : 'Expand all epics'
      "
      @click.stop="toggleAllEpics"
      @keydown.stop="handleEpicKeydown"
    >
      <span
        class="mdi"
        :class="epicExpansionState ? 'mdi-menu-down' : 'mdi-menu-right'"
        aria-hidden="true"
      />
    </span>
    <span class="gantt-task-name-label">Task Name</span>
    <UniTooltip
      v-if="unscheduledState.unscheduled > 0"
      :text="tooltipText"
      location="top"
    >
      <template #activator="{ props: activatorProps }">
        <span
          v-bind="activatorProps"
          class="gantt-unscheduled-alert"
          role="button"
          tabindex="0"
          aria-label="Unscheduled task alert"
          @click.stop="toggleUnscheduledHighlight"
          @keydown.stop="handleKeydown"
        >
          <span class="mdi mdi-alert-octagon-outline" aria-hidden="true" />
        </span>
      </template>
    </UniTooltip>
  </div>
</template>

<style scoped>
.gantt-task-name-header {
  position: relative;
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: flex-start;
  gap: 4px;
}

.gantt-collapse-all {
  display: inline-flex;
  width: 22px;
  height: 22px;
  flex: 0 0 22px;
  align-items: center;
  justify-content: center;
  color: #99b6d6;
  cursor: pointer;
  font-size: 20px;
  line-height: 1;
}

.gantt-task-name-label {
  flex: 0 0 auto;
}

.gantt-collapse-all:focus-visible,
.gantt-unscheduled-alert:focus-visible {
  outline: 2px solid #ff6b78;
  outline-offset: 2px;
}

.gantt-unscheduled-alert {
  position: absolute;
  right: 0;
  display: inline-flex;
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  align-items: center;
  justify-content: center;
  color: #ff6b78;
  cursor: pointer;
  font-size: 26px;
  line-height: 1;
}
</style>
