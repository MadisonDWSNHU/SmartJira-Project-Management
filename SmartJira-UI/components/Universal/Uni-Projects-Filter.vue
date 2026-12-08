<script setup lang="ts" generic="T extends number | string | null | undefined">
withDefaults(
  defineProps<{
    modelValue: T
    items: { title: string; value: T }[]
    label?: string
    density?: 'default' | 'comfortable' | 'compact'
  }>(),
  { label: 'Filter', density: 'compact' },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: T): void
}>()
</script>

<template>
  <v-autocomplete
    :model-value="modelValue"
    :items="items"
    :label="label"
    :density="density"
    auto-select-first
    aria-label="Filter by Jira project"
    variant="outlined"
    hide-details
    class="project-select"
    @update:model-value="emit('update:modelValue', $event)"
  />
</template>

<style scoped>
.project-select {
  width: 280px;
  min-width: 0;
  max-width: 100%;
  color: #eef7ff;
}

.project-select :deep(.v-field-label) {
  font-size: 16px;
}
</style>
