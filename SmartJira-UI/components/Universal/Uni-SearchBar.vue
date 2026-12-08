<script setup lang="ts">
const props = defineProps<{
  modelValue: string
  label: string
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
}>()

const handleUpdateModelValue = (value: string | null | undefined) => {
  emit('update:modelValue', value ?? '')
}
</script>

<template>
  <v-text-field
    :model-value="props.modelValue"
    prepend-inner-icon="mdi-magnify"
    :label="props.label"
    theme="dark"
    variant="outlined"
    density="comfortable"
    hide-details
    class="search-field"
    @update:model-value="handleUpdateModelValue"
  />
</template>

<style scoped>
.search-field {
  flex: 0 1 auto;
  width: min(260px, 100%);
  color: #d6e8f6;
}

.search-field :deep(.v-field) {
  border-radius: 10px;
  background: rgba(8, 35, 59, 0.55);
}

.search-field :deep(.v-field__outline) {
  color: #74a2c6;
}
</style>
