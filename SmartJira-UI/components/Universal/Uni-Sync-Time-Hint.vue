<template>
  <p class="schedule-hint">
    <v-icon icon="mdi-information-outline" size="20" aria-hidden="true" />
    <span>Leave a time blank to keep its saved value.</span>
  </p>
</template>

<style scoped>
.schedule-hint {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin: 0;
  padding: 12px 14px;
  background: rgba(105, 183, 238, 0.08);
  border: 1px solid rgba(105, 183, 238, 0.2);
  border-radius: 8px;
  color: #c4dced;
  font-size: 0.875rem;
  line-height: 1.5;
}

.schedule-hint .v-icon {
  color: #8ecbf5;
  flex-shrink: 0;
  margin-top: 1px;
}
</style>
