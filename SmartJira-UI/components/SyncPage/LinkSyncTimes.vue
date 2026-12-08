<script setup lang="ts">
import { computed, ref } from 'vue'
import { useNotifications } from '~/composables/useNotifications'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import UniDialogCard from '~/components/Universal/Uni-dialog-card.vue'
import SyncTimeInputs from '~/components/Universal/Uni-Sync-Time-Inputs.vue'
import SyncTimeHint from '~/components/Universal/Uni-Sync-Time-Hint.vue'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import { getSyncProjectConfigs, updateProjectSyncConfig } from '@/services/sync'
import { getApiErrorMessage } from '@/utils/Universal/api-errors'

const props = defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ (event: 'updated'): void }>()
const dialog = ref(false)
const submitting = ref(false)
const attemptedSubmit = ref(false)
const primaryTime = ref('')
const secondaryTime = ref('')
const hasChanges = computed(() =>
  Boolean(primaryTime.value || secondaryTime.value),
)
const {
  showSnackbar,
  snackbarMessage: message,
  snackbarType,
  notify,
} = useNotifications()
const validTime = (value: string) =>
  /^([01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?$/.test(value)
const primaryError = computed(() => {
  if (!attemptedSubmit.value) return ''
  if (!primaryTime.value.trim()) return 'The first sync time is required.'
  return validTime(primaryTime.value.trim())
    ? ''
    : 'Enter a valid first sync time.'
})
const secondaryError = computed(() =>
  attemptedSubmit.value &&
  secondaryTime.value.trim() &&
  !validTime(secondaryTime.value.trim())
    ? 'Enter a valid second sync time.'
    : '',
)

const openDialog = () => {
  if (props.disabled || submitting.value) return
  primaryTime.value = ''
  secondaryTime.value = ''
  attemptedSubmit.value = false
  showSnackbar.value = false
  dialog.value = true
}

const save = async () => {
  if (props.disabled || submitting.value) return
  attemptedSubmit.value = true
  if (primaryError.value || secondaryError.value) return
  const primary = primaryTime.value.trim()
  const secondary = secondaryTime.value.trim()
  submitting.value = true
  showSnackbar.value = false

  try {
    // Fetch the complete list rather than the current filtered table page.
    const configs = await getSyncProjectConfigs()
    const ids = [...new Set(configs.map((config) => config.id))]
    if (!ids.length) throw new Error('No configurations')
    if (ids.some((id) => !Number.isSafeInteger(id) || id <= 0)) {
      throw new Error('Invalid configuration IDs')
    }

    const failures: string[] = []
    let updated = 0
    // Each update also reschedules backend jobs; avoid flooding the scheduler.
    for (const id of ids) {
      try {
        await updateProjectSyncConfig(id, primary, secondary || undefined)
        updated++
      } catch (error: unknown) {
        failures.push(
          getApiErrorMessage(
            error,
            'Unable to update a project sync schedule. Please try again.',
          ),
        )
      }
    }

    if (updated) emit('updated')
    if (failures.length) {
      notify([...new Set(failures)].join('\n'), 'error')
    } else {
      dialog.value = false
      notify(
        'Universal sync times applied to all project configurations.',
        'success',
      )
    }
  } catch (error: unknown) {
    notify(
      getApiErrorMessage(
        error,
        'Unable to apply universal sync times. Check that project configurations are available and try again.',
      ),
      'error',
    )
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="universal-sync-control">
    <UniTooltip text="Create a universal sync time">
      <template #activator="{ props: tooltipProps }">
        <v-btn
          v-bind="tooltipProps"
          icon="mdi-link-variant"
          size="small"
          variant="text"
          class="link-button"
          aria-label="Create a universal sync time"
          :disabled="disabled || submitting"
          :loading="submitting"
          @click.stop="openDialog"
        />
      </template>
    </UniTooltip>

    <UniDialogCard
      v-model="dialog"
      title="Link all Sync Times"
      close-label="Close link sync times modal"
      :busy="submitting"
      :loading="submitting"
      :has-changes="hasChanges"
      :disabled="disabled"
      @complete="save"
    >
      <SyncTimeInputs
        v-model:primary="primaryTime"
        v-model:secondary="secondaryTime"
        step="any"
        :disabled="submitting"
        :primary-error="primaryError"
        :secondary-error="secondaryError"
      />
      <SyncTimeHint />
    </UniDialogCard>
    <UniSnackbar v-model="showSnackbar" :type="snackbarType">{{
      message
    }}</UniSnackbar>
  </div>
</template>

<style scoped>
.universal-sync-control {
  display: inline-flex;
}

.link-button {
  color: #eef7ff;
}
</style>
