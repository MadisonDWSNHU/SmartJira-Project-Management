<script setup lang="ts">
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import UniDialogCard from '~/components/Universal/Uni-dialog-card.vue'
import SyncTimeInputs from '~/components/Universal/Uni-Sync-Time-Inputs.vue'
import SyncTimeHint from '~/components/Universal/Uni-Sync-Time-Hint.vue'
import { computed, ref } from 'vue'
import {
  updateProjectSyncConfig,
  type SyncProjectConfig,
} from '@/services/sync'

const props = defineProps<{
  row: SyncProjectConfig
}>()

const emit = defineEmits<{
  (event: 'updated'): void
}>()

const dialog = ref(false)
const submitting = ref(false)
const successMessage = ref('')
const errorMessage = ref('')
const successSnackbar = ref(false)
const errorSnackbar = ref(false)

const form = ref({
  sync_time_primary: '',
  sync_time_secondary: '',
})

const originalTimes = ref({
  sync_time_primary: '',
  sync_time_secondary: '',
})

const showSuccess = (message: string) => {
  errorSnackbar.value = false
  successMessage.value = message
  successSnackbar.value = true
}

const showError = (message: string) => {
  successSnackbar.value = false
  errorMessage.value = message
  errorSnackbar.value = true
}

const getErrorMessage = getApiErrorMessage

// Native time inputs require 24-hour values, while saved times may include AM/PM.
const toTimeInputValue = (value?: string | null): string => {
  const match = value
    ?.trim()
    .match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?\s*(AM|PM)?$/i)
  if (!match) return ''

  let hour = Number(match[1])
  const minute = Number(match[2])
  const second = Number(match[3] || 0)
  const period = match[4]?.toUpperCase()

  if (minute > 59 || second > 59) return ''
  if (period) {
    if (hour < 1 || hour > 12) return ''
    hour = (hour % 12) + (period === 'PM' ? 12 : 0)
  } else if (hour > 23) {
    return ''
  }

  const time = `${String(hour).padStart(2, '0')}:${match[2]}`
  return second ? `${time}:${match[3]}` : time
}

const pendingTimes = computed(() => {
  const primary = toTimeInputValue(form.value.sync_time_primary)
  const secondary = toTimeInputValue(form.value.sync_time_secondary)
  return {
    primary:
      primary && primary !== originalTimes.value.sync_time_primary
        ? primary
        : undefined,
    secondary:
      secondary && secondary !== originalTimes.value.sync_time_secondary
        ? secondary
        : undefined,
  }
})

const hasChanges = computed(
  () =>
    pendingTimes.value.primary !== undefined ||
    pendingTimes.value.secondary !== undefined,
)

const openDialog = () => {
  if (submitting.value) return

  successMessage.value = ''
  errorMessage.value = ''
  successSnackbar.value = false
  errorSnackbar.value = false

  form.value = {
    sync_time_primary: toTimeInputValue(props.row.sync_time_one),
    sync_time_secondary: toTimeInputValue(props.row.sync_time_two),
  }

  originalTimes.value = {
    sync_time_primary: form.value.sync_time_primary,
    sync_time_secondary: form.value.sync_time_secondary,
  }

  dialog.value = true
}

const saveConfig = async () => {
  if (submitting.value || !hasChanges.value) return

  successSnackbar.value = false
  errorSnackbar.value = false

  // Blank fields keep their saved values; send only actual schedule changes.
  const { primary: syncTimeOne, secondary: syncTimeTwo } = pendingTimes.value

  const projectConfigId = props.row.id

  if (!Number.isSafeInteger(projectConfigId) || projectConfigId <= 0) {
    showError('Unable to locate the sync configuration.')
    return
  }

  submitting.value = true

  try {
    await updateProjectSyncConfig(projectConfigId, syncTimeOne, syncTimeTwo)

    showSuccess('Sync configuration updated.')
    dialog.value = false
    emit('updated')
  } catch (err: unknown) {
    showError(getErrorMessage(err, 'Sync configuration could not be updated.'))
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div>
    <v-btn
      icon
      size="small"
      variant="text"
      class="edit-btn"
      aria-label="Edit sync schedule"
      :disabled="submitting"
      @click="openDialog"
    >
      <v-icon icon="mdi-square-edit-outline" size="30" />
    </v-btn>

    <UniDialogCard
      v-model="dialog"
      title="Edit Sync Schedule"
      close-label="Close edit sync schedule"
      :busy="submitting"
      :loading="submitting"
      :has-changes="hasChanges"
      @complete="saveConfig"
    >
      <div class="edit-info">
        <div class="project-row">
          <v-icon
            icon="mdi-jira"
            class="jira-icon"
            size="32"
            aria-hidden="true"
          />
          <strong>Jira:</strong>
          <span>{{ row.jira_project_name || row.jira_project_key }}</span>
        </div>
      </div>

      <v-divider class="schedule-divider" />

      <SyncTimeInputs
        v-model:primary="form.sync_time_primary"
        v-model:secondary="form.sync_time_secondary"
        primary-label="Sync Time 1 (optional)"
        step="any"
        :disabled="submitting"
      />

      <SyncTimeHint />
    </UniDialogCard>

    <UniSnackbar v-model="successSnackbar" timeout="4000" type="success">
      {{ successMessage }}
    </UniSnackbar>

    <UniSnackbar v-model="errorSnackbar" timeout="5000" type="error">
      {{ errorMessage }}
    </UniSnackbar>
  </div>
</template>

<style scoped>
.edit-btn {
  color: var(--smart-green);
}

.edit-info {
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
  padding: 16px 20px;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(200, 225, 245, 0.25);
  border-radius: 10px;
  overflow-wrap: anywhere;
}

.project-row {
  display: grid;
  grid-template-columns: 32px 110px minmax(0, 1fr);
  align-items: center;
  gap: 12px;
  font-size: 1.05rem;
}

.jira-icon {
  color: #2684ff;
}

.schedule-divider {
  border-color: rgba(200, 225, 245, 0.3);
  opacity: 1;
  margin: 2px 0;
}

@media (max-width: 540px) {
  .project-row {
    grid-template-columns: 28px minmax(0, 1fr);
    gap: 6px 10px;
  }

  .project-row span {
    grid-column: 2;
  }
}
</style>
