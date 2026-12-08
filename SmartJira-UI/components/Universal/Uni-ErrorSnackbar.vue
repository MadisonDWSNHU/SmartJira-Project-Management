<script setup lang="ts">
import { ref, watch } from 'vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'

const props = defineProps<{ message: string }>()
const open = ref(false)
watch(
  () => props.message,
  (message) => {
    open.value = Boolean(message)
  },
  { immediate: true },
)
</script>

<template>
  <UniSnackbar v-model="open" type="error">{{ message }}</UniSnackbar>
</template>
