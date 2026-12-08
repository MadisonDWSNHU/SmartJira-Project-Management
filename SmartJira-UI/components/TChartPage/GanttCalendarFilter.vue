<script setup lang="ts">
const selectedDatesFilter = defineModel<string>({ required: true })
</script>

<template>
  <div class="date-tabs" role="group" aria-label="Timeline zoom">
    <button
      type="button"
      :aria-pressed="selectedDatesFilter === 'days'"
      @click="selectedDatesFilter = 'days'"
    >
      Days
    </button>
    <button
      type="button"
      :aria-pressed="selectedDatesFilter === 'weeks'"
      @click="selectedDatesFilter = 'weeks'"
    >
      Weeks
    </button>
    <button
      type="button"
      :aria-pressed="selectedDatesFilter === 'months'"
      @click="selectedDatesFilter = 'months'"
    >
      Months
    </button>
    <button
      type="button"
      :aria-pressed="selectedDatesFilter === 'quarters'"
      @click="selectedDatesFilter = 'quarters'"
    >
      Quarters
    </button>
  </div>
</template>

<style scoped>
/* Group the timeline zoom buttons and push them to the toolbar's right edge. */
.date-tabs {
  display: inline-flex;
  flex: 0 0 auto;
  margin-left: auto;
  overflow: hidden;
  border: 1px solid #24507f;
  border-radius: 8px;
}

/* Apply shared spacing, typography, and pointer feedback to zoom buttons. */
.date-tabs button {
  padding: 8px 12px;
  border: 0;
  background: transparent;
  color: #a6bbd8;
  font: inherit;
  cursor: pointer;
}

/* Draw dividers between neighboring zoom buttons. */
.date-tabs button + button {
  border-left: 1px solid #24507f;
}

/* Highlight the selected timeline zoom level. */
.date-tabs button[aria-pressed='true'] {
  background: #174270;
  color: #eef7ff;
  font-weight: 600;
}
</style>
