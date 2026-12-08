<script setup lang="ts">
import { computed, ref } from 'vue'
import UniDialogCard from '~/components/Universal/Uni-dialog-card.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import SyncTimeInputs from '~/components/Universal/Uni-Sync-Time-Inputs.vue'
import { useNotifications } from '~/composables/useNotifications'
import { addHistogramProject } from '~/services/histogram'
import {
  createProjectSyncConfig,
  getJiraProjects,
  getSyncProjectConfigs,
} from '~/services/sync'
import { useSyncStatusStore } from '~/stores/sync-status'
import { getApiErrorMessage } from '~/utils/Universal/api-errors'

const emit = defineEmits<{ updated: [] }>()
const syncStatus = useSyncStatusStore()
const { showSnackbar, snackbarMessage, snackbarType, notify } =
  useNotifications()
const dialog = ref(false)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const projectId = ref<number | null>(null)
const options = ref<{ title: string; value: number }[]>([])
const primaryTime = ref('')
const secondaryTime = ref('')
const validTime = (value: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(value)
const canSubmit = computed(
  () =>
    options.value.some(({ value }) => value === projectId.value) &&
    validTime(primaryTime.value) &&
    (!secondaryTime.value || validTime(secondaryTime.value)),
)

async function loadProjects() {
  loading.value = true
  error.value = ''
  try {
    const [projects, configs] = await Promise.all([
      getJiraProjects(),
      getSyncProjectConfigs(),
    ])
    const scheduled = new Set(
      configs
        .filter((config) => config.sync_time_one || config.sync_time_two)
        .map((config) => config.project_id),
    )
    options.value = projects
      .map(({ id, key, name }) => ({
        title: `${name} (${key})`,
        value: Number(id),
      }))
      .filter(({ value }) => !scheduled.has(value))
      .sort((a, b) => a.title.localeCompare(b.title))
  } catch (err) {
    options.value = []
    error.value = getApiErrorMessage(err, 'Unable to load mock Jira projects.')
  } finally {
    loading.value = false
  }
}

function openDialog() {
  projectId.value = null
  primaryTime.value = ''
  secondaryTime.value = ''
  dialog.value = true
  void loadProjects()
}

async function saveConfig() {
  const id = projectId.value
  if (saving.value || loading.value || !canSubmit.value || id === null) return

  saving.value = true
  error.value = ''
  try {
    await createProjectSyncConfig(
      id,
      primaryTime.value,
      secondaryTime.value || undefined,
    )
  } catch (err) {
    error.value = getApiErrorMessage(
      err,
      'Unable to create the sync configuration.',
    )
    saving.value = false
    return
  }

  dialog.value = false
  const [histogram, sync] = await Promise.allSettled([
    addHistogramProject(id),
    syncStatus.runProjectSync(id),
  ])
  saving.value = false
  emit('updated')
  const failures = []
  if (histogram.status === 'rejected')
    failures.push('Histogram inclusion failed.')
  if (sync.status === 'rejected')
    failures.push(getApiErrorMessage(sync.reason, 'Initial sync failed.'))
  notify(
    ['Sync schedule created.', ...failures].join(' '),
    failures.length ? 'error' : 'success',
  )
}
</script>

<template>
  <div>
    <v-btn
      color="primary"
      variant="flat"
      prepend-icon="mdi-table-plus"
      class="create-btn"
      :disabled="saving || syncStatus.syncAllLoading"
      @click="openDialog"
    >
      Create Config
    </v-btn>

    <UniDialogCard
      v-model="dialog"
      close-label="Close create sync configuration"
      :busy="saving"
      :loading="saving"
      :has-changes="canSubmit"
      :disabled="loading"
      @complete="saveConfig"
    >
      <section class="form-section" aria-labelledby="jira-project-heading">
        <h2 id="jira-project-heading" class="section-title">Jira Project</h2>
        <div class="field-group">
          <v-select
            v-model="projectId"
            label="Select Jira Project"
            :items="options"
            :loading="loading"
            :disabled="loading || saving"
            no-data-text="No Jira projects available without an existing sync schedule."
            :menu-props="{ maxHeight: 280 }"
            variant="outlined"
            density="default"
            hide-details="auto"
          />
          <p v-if="error" class="field-warning" role="alert">
            <v-icon
              icon="mdi-alert-circle-outline"
              size="18"
              aria-hidden="true"
            />
            <span>{{ error }}</span>
          </p>
          <v-btn
            v-if="error && !options.length"
            variant="text"
            @click="loadProjects"
          >
            Retry
          </v-btn>
        </div>
      </section>

      <v-divider class="section-divider" />

      <section class="form-section" aria-labelledby="schedule-heading">
        <h2 id="schedule-heading" class="section-title">Sync Times</h2>
        <SyncTimeInputs
          v-model:primary="primaryTime"
          v-model:secondary="secondaryTime"
          primary-label="Sync Time 1 (required)"
          :disabled="projectId === null || loading || saving"
        />
      </section>
    </UniDialogCard>

    <UniSnackbar v-model="showSnackbar" timeout="5000" :type="snackbarType">
      {{ snackbarMessage }}
    </UniSnackbar>
  </div>
</template>

<style scoped>
.create-btn {
  background: var(--smart-btn-background);
  color: #fff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
  font-size: 1rem;
  padding: 0.7rem 1.4rem;
  min-height: 44px;
}

.form-section:first-child .section-title {
  padding-right: 40px;
}

.form-section {
  display: flex;
  flex-direction: column;
  gap: var(--modal-section-gap);
}

.form-section :deep(.v-label) {
  font-size: 0.85rem;
}

.section-divider {
  opacity: 0.25;
}

.field-group {
  min-width: 0;
}

.form-section :deep(.v-field) {
  background: rgba(8, 41, 68, 0.18);
  border-radius: 8px;
}

.field-warning {
  display: flex;
  align-items: flex-start;
  gap: 0.35rem;
  margin: 0.4rem 0 0;
  color: #ffdf70;
  font-size: 0.8rem;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.field-warning .v-icon {
  flex-shrink: 0;
  margin-top: 0.05rem;
}
</style>
