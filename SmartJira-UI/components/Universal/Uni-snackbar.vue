<script setup lang="ts">
import { computed, onScopeDispose, useId, watch } from 'vue'
import { useState } from '#app'

defineOptions({ inheritAttrs: false })
const open = defineModel<boolean>({ default: false })
const props = withDefaults(
  defineProps<{
    type?: 'success' | 'error'
    timeout?: number | string
  }>(),
  { type: 'error', timeout: 7000 },
)
const isError = computed(() => props.type === 'error')
// Display simultaneous failures one at a time so messages never overlap.
const queue = useState<string[]>('uni-snackbar-queue', () => [])
const id = useId()
const remove = () => {
  queue.value = queue.value.filter((entry) => entry !== id)
}
watch(
  open,
  (value) => {
    if (value && !queue.value.includes(id)) queue.value.push(id)
    if (!value) remove()
  },
  { immediate: true, flush: 'sync' },
)
onScopeDispose(remove)
const visible = computed({
  get: () => open.value && queue.value[0] === id,
  set: (value) => {
    if (!value) open.value = false
  },
})
</script>

<template>
  <v-snackbar
    v-model="visible"
    location="bottom center"
    position="fixed"
    variant="flat"
    :timeout="isError ? 8000 : timeout"
    :color="isError ? '#b42318' : '#2f8f6b'"
    :z-index="10000"
    class="uni-snackbar"
    rounded="lg"
  >
    <div
      class="uni-snackbar-body"
      :role="isError ? 'alert' : 'status'"
      :aria-live="isError ? 'assertive' : 'polite'"
    >
      <v-icon
        :icon="isError ? 'mdi-alert-circle' : 'mdi-check-circle'"
        size="44"
        aria-hidden="true"
      />
      <div class="uni-snackbar-message" tabindex="0">
        <slot />
      </div>
      <v-btn
        icon="mdi-close"
        variant="text"
        size="small"
        aria-label="Dismiss notification"
        @click="open = false"
      />
    </div>
  </v-snackbar>
</template>

<style scoped>
/* Ignore application layout offsets so the snackbar centers on the viewport. */
.uni-snackbar {
  padding: 0;
  margin: 0;
  margin-inline-end: 0;
}
.uni-snackbar :deep(.v-snackbar__wrapper) {
  width: min(560px, calc(100vw - 32px));
  min-width: 0;
  max-width: calc(100vw - 32px);
  height: 144px;
  margin: 0 0 max(24px, env(safe-area-inset-bottom));
  border-radius: 12px;
}
.uni-snackbar :deep(.v-snackbar__content) {
  width: 100%;
  padding: 20px;
}
.uni-snackbar-body {
  display: flex;
  align-items: center;
  gap: 16px;
  height: 104px;
  color: white;
}
.uni-snackbar-body > .v-icon,
.uni-snackbar-body > .v-btn {
  flex-shrink: 0;
}
.uni-snackbar-message {
  flex: 1;
  min-width: 0;
  max-height: 104px;
  overflow-y: auto;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
  font-size: 14px;
  line-height: 1.5;
}
</style>
