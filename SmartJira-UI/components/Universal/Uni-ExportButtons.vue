<script setup lang="ts">
const props = defineProps<{
  loading?: {
    csv?: boolean
    txt?: boolean
    pdf?: boolean
  }
}>()

const emit = defineEmits<{
  (e: 'export', type: 'csv' | 'txt' | 'pdf'): void
}>()

const onExport = (type: 'csv' | 'txt' | 'pdf') => {
  emit('export', type)
}
</script>

<template>
  <div class="export-actions">
    <v-btn
      class="export-btn export-csv"
      size="large"
      variant="flat"
      icon="mdi-file-delimited"
      aria-label="Export CSV"
      :loading="props.loading?.csv"
      :disabled="props.loading?.csv"
      @click="onExport('csv')"
    />
    <v-btn
      class="export-btn export-txt"
      size="large"
      variant="flat"
      icon="mdi-file-document-outline"
      aria-label="Export TXT"
      :loading="props.loading?.txt"
      :disabled="props.loading?.txt"
      @click="onExport('txt')"
    />
    <v-btn
      class="export-btn export-pdf"
      size="large"
      variant="flat"
      icon="mdi-file-pdf-box"
      aria-label="Export PDF"
      :loading="props.loading?.pdf"
      :disabled="props.loading?.pdf"
      @click="onExport('pdf')"
    />
  </div>
</template>

<style scoped>
.export-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.export-btn {
  width: 48px;
  height: 44px;
  min-width: 48px;
  border-radius: 10px;
  color: #08243a;
  box-shadow: 0 10px 22px rgba(0, 0, 0, 0.25);
}

.export-btn :deep(.v-icon) {
  font-size: 30px;
}

.export-csv {
  background: linear-gradient(135deg, #8fc8ef, #2d83bf);
  color: #0f3f70;
}

.export-txt {
  background: linear-gradient(135deg, #d8ecff, #75b4e5);
  color: #0f3f70;
}

.export-pdf {
  background: linear-gradient(135deg, #69b7ee, #1f6da8);
  color: #f8fcff;
}
</style>
