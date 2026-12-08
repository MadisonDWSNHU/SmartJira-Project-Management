<script setup lang="ts">
const props = defineProps<{
  value: number
  label?: string
}>()
</script>

<template>
  <div class="summary">
    <span class="summary-label">{{ props.label || 'Total Tasks' }}</span>
    <span class="summary-value">{{ props.value }}</span>
  </div>
</template>

<style scoped>
.summary {
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  padding: 0.35rem 0.75rem;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}

.summary-label {
  font-weight: 700;
  color: #eef7ff;
}

.summary-value {
  background: rgba(0, 0, 0, 0.25);
  padding: 0.15rem 0.5rem;
  border-radius: 6px;
}
</style>
