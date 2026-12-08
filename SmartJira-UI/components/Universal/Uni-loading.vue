<script setup lang="ts">
withDefaults(
  defineProps<{
    label?: string
    size?: number | string
  }>(),
  { label: 'Loading', size: 32 },
)
</script>

<template>
  <span class="uni-loading" role="status" :aria-label="label">
    <v-progress-circular
      indeterminate
      :size="size"
      :width="3"
      color="currentColor"
      aria-hidden="true"
    />
  </span>
</template>

<style scoped>
.uni-loading {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
</style>
