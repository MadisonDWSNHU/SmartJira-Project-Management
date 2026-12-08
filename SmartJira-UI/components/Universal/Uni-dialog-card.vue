<script setup lang="ts">
import { useTemplateRef } from 'vue'
import { useModalPosition } from '@/composables/useModalPosition'

const dialog = defineModel<boolean>({ required: true })
withDefaults(
  defineProps<{
    title?: string
    closeLabel: string
    busy?: boolean
    loading?: boolean
    hasChanges?: boolean
    disabled?: boolean
  }>(),
  {
    busy: false,
    loading: false,
    disabled: false,
    hasChanges: false,
  },
)

const emit = defineEmits<{ (event: 'complete'): void }>()
const dialogCard = useTemplateRef<{ $el: HTMLElement }>('dialogCard')
const { dialogContentStyle, anchorDialog } = useModalPosition(
  dialog,
  dialogCard,
)
</script>

<template>
  <v-dialog
    v-model="dialog"
    max-width="560"
    :persistent="busy"
    :content-props="{ style: dialogContentStyle }"
  >
    <v-card ref="dialogCard" class="dialog-card">
      <v-btn
        class="dialog-close"
        icon="mdi-close"
        variant="text"
        size="small"
        :aria-label="closeLabel"
        :disabled="busy"
        @click="dialog = false"
      />
      <v-card-text class="dialog-body">
        <h2 v-if="title" class="dialog-title">{{ title }}</h2>
        <slot :anchor-dialog="anchorDialog" />
      </v-card-text>
      <v-card-actions class="dialog-actions">
        <v-spacer />
        <slot name="actions">
          <v-btn
            variant="tonal"
            class="complete-btn"
            :loading="loading"
            :disabled="busy || !hasChanges || disabled"
            @click="emit('complete')"
          >
            Complete
          </v-btn>
        </slot>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.dialog-card {
  --modal-section-gap: 1.8rem;
  position: relative;
  min-height: min(470px, calc(100dvh - 48px));
  background: linear-gradient(145deg, #14527f, #082f4f);
  color: #eef7ff;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 14px;
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
}

.dialog-close {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 1;
}

.dialog-body {
  display: flex;
  flex-direction: column;
  gap: var(--modal-section-gap);
  padding: 1.5rem;
}

.dialog-title,
:deep(.section-title) {
  margin: 0;
  font-family: inherit;
  font-size: 1.1rem;
  font-weight: 700;
  line-height: 1.5;
  text-align: left;
  color: #eef7ff;
}

.dialog-title {
  padding-right: 40px;
}

.dialog-actions {
  justify-content: flex-end;
  padding: 0.5rem 1.5rem 1.5rem;
}

.complete-btn {
  box-sizing: border-box;
  background: var(--smart-btn-background);
  color: #fff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
  font-size: 1rem;
  padding: 0 1rem;
  height: 44px;
  min-height: 44px;
  width: 140px;
  max-width: 100%;
  border-radius: 4px;
}
</style>
