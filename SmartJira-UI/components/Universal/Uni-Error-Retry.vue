<script setup lang="ts">
withDefaults(
  defineProps<{
    message: string
    loading?: boolean
    inline?: boolean
  }>(),
  { loading: false, inline: false },
)

const emit = defineEmits<{ (event: 'retry'): void }>()
</script>

<template>
  <div
    class="error-retry"
    :class="{ 'error-retry-inline': inline }"
    role="alert"
  >
    <p class="error-retry-message">{{ message }}</p>
    <v-btn
      class="error-retry-button"
      variant="outlined"
      prepend-icon="mdi-refresh"
      size="small"
      :disabled="loading"
      @click="emit('retry')"
    >
      Retry
    </v-btn>
  </div>
</template>

<style scoped>
.error-retry {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 12px 16px;
  color: #a0bfdf;
  text-align: center;
}

.error-retry-inline {
  flex-direction: row;
  justify-content: space-between;
  flex-shrink: 0;
  text-align: left;
}

.error-retry-message,
.error-retry-button {
  font-family: inherit;
  font-size: 14px;
  font-weight: 400;
  line-height: 1.5;
}

.error-retry-message {
  margin: 0;
}

.error-retry-button {
  flex-shrink: 0;
  color: inherit;
  text-transform: none;
  letter-spacing: normal;
}
</style>
