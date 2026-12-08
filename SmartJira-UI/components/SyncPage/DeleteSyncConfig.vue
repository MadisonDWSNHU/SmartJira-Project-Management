<script setup lang="ts">
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import UniDialogCard from '~/components/Universal/Uni-dialog-card.vue'
import { ref } from 'vue'
import {
  deleteProjectSyncConfig,
  type SyncProjectConfig,
} from '@/services/sync'

const props = defineProps<{
  row: SyncProjectConfig
}>()

const emit = defineEmits<{
  (event: 'deleted'): void
}>()

const dialog = ref(false)
const submitting = ref(false)
const errorMessage = ref('')
const errorSnackbar = ref(false)

const showError = (message: string) => {
  errorMessage.value = message
  errorSnackbar.value = true
}

const getErrorMessage = getApiErrorMessage

const openDialog = () => {
  if (submitting.value) return

  errorMessage.value = ''
  errorSnackbar.value = false

  dialog.value = true
}

const deleteConfig = async () => {
  if (submitting.value) return

  errorSnackbar.value = false

  const projectConfigId = props.row.id

  if (!Number.isSafeInteger(projectConfigId) || projectConfigId <= 0) {
    showError('Unable to locate the sync configuration.')
    return
  }

  submitting.value = true

  try {
    await deleteProjectSyncConfig(projectConfigId)

    dialog.value = false
    emit('deleted')
  } catch (err: unknown) {
    showError(getErrorMessage(err, 'Sync configuration could not be deleted.'))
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
      class="delete-icon"
      aria-label="Delete project config"
      :disabled="submitting"
      @click="openDialog"
    >
      <v-icon icon="mdi-trash-can" size="30" />
    </v-btn>

    <UniDialogCard
      v-model="dialog"
      title="Delete Sync Config"
      close-label="Close delete config modal"
      :busy="submitting"
    >
      <div class="project-card">
        <span class="project-label">
          <v-icon
            icon="mdi-jira"
            class="jira-icon"
            size="32"
            aria-hidden="true"
          />
          Jira
        </span>
        <strong class="project-name">{{
          row.jira_project_name || row.jira_project_key
        }}</strong>
      </div>
      <p>
        Deleting this configuration also removes the project's synced tasks,
        history, and schedule.
      </p>
      <template #actions>
        <v-btn
          variant="flat"
          class="confirm-delete-btn"
          :loading="submitting"
          :disabled="submitting"
          @click="deleteConfig"
        >
          Delete
        </v-btn>
      </template>
    </UniDialogCard>

    <UniSnackbar v-model="errorSnackbar" timeout="5000" type="error">
      {{ errorMessage }}
    </UniSnackbar>
  </div>
</template>

<style scoped>
.delete-icon {
  color: var(--smart-red);
}

.project-card {
  display: flex;
  flex-direction: column;
  align-self: stretch;
  justify-content: center;
  gap: 6px;
  min-width: 0;
  min-height: 110px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(200, 225, 245, 0.28);
  border-radius: 8px;
  overflow-wrap: anywhere;
}

.project-label {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #bed4e7;
  font-size: 1rem;
}

.project-name {
  font-size: 1.15rem;
  line-height: 1.35;
  font-weight: 700;
  overflow-wrap: anywhere;
  word-break: normal;
  hyphens: none;
}

.jira-icon {
  color: #2684ff;
}

.confirm-delete-btn {
  background: linear-gradient(135deg, #7a1e1e, #4b0f0f);
  color: #fff;
  box-shadow: 0 12px 28px rgba(122, 30, 30, 0.45);
  min-width: 130px;
  min-height: 50px;
  border-radius: 7px;
  font-size: 1.1rem;
  font-weight: 700;
  text-transform: none;
}

@media (max-width: 540px) {
  .project-card {
    min-height: 100px;
  }
}
</style>
