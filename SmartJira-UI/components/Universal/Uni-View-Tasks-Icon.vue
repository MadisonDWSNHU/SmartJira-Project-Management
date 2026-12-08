<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'

defineProps<{
  to: RouteLocationRaw
  ariaLabel: string
  disabled?: boolean
}>()
</script>

<template>
  <v-btn
    type="button"
    :disabled="disabled"
    @click="!disabled && navigateTo(to)"
    :aria-label="ariaLabel"
    variant="tonal"
    size="small"
    class="view-tasks-btn"
    append-icon="mdi-arrow-right"
  >
    <slot>View tasks</slot>
  </v-btn>
</template>

<style scoped>
.view-tasks-btn {
  flex-shrink: 0;
  color: #b9dcf6;
  text-transform: none;
  letter-spacing: normal;
}
</style>
