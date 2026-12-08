<script setup lang="ts">
const primary = defineModel<string>('primary', { required: true })
const secondary = defineModel<string>('secondary', { required: true })

withDefaults(
  defineProps<{
    disabled?: boolean
    primaryError?: string
    secondaryError?: string
    primaryLabel?: string
    step?: number | string
  }>(),
  {
    disabled: false,
    primaryError: '',
    secondaryError: '',
    primaryLabel: 'Sync Time 1',
    step: 60,
  },
)
</script>

<template>
  <div class="time-row">
    <v-text-field
      v-model="primary"
      class="config-text-field"
      :label="primaryLabel"
      type="time"
      :step="step"
      :disabled="disabled"
      :error="Boolean(primaryError)"
      :error-messages="primaryError"
      hide-details="auto"
      variant="outlined"
      density="default"
    />
    <v-text-field
      v-model="secondary"
      class="config-text-field"
      label="Sync Time 2 (optional)"
      type="time"
      :step="step"
      :disabled="disabled"
      :error="Boolean(secondaryError)"
      :error-messages="secondaryError"
      hide-details="auto"
      variant="outlined"
      density="default"
    />
  </div>
</template>

<style scoped>
.time-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
  align-items: start;
}

.config-text-field {
  min-width: 0;
  font-size: 0.85rem;
}

.config-text-field :deep(.v-label) {
  font-size: 0.85rem;
}

.config-text-field :deep(.v-field) {
  min-height: var(--v-input-control-height);
  height: var(--v-input-control-height);
  background: rgba(8, 41, 68, 0.18);
  border-radius: 8px;
}

.config-text-field :deep(.v-field__input) {
  box-sizing: border-box;
  min-height: 0;
  height: var(--v-input-control-height);
}

@media (max-width: 480px) {
  .time-row {
    grid-template-columns: 1fr;
  }
}
</style>
