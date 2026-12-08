<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import UniProjectsFilter from '~/components/Universal/Uni-Projects-Filter.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import type { OverviewProject } from '~/services/projects'
import { useAuthStore } from '~/stores/auth'
import { projectDaysUntil } from '~/utils/HomeIndividualProject/individualProjectOverview'

const auth = useAuthStore()

const props = defineProps<{
  projects: OverviewProject[]
  project: OverviewProject | null
  loading: boolean
  error: string
}>()
const selectedProjectId = defineModel<number | null>('selectedProjectId', {
  required: true,
})
const goLiveDate = defineModel<string>('goLiveDate', { required: true })
const emit = defineEmits<{ retry: [] }>()

const today = ref(new Date())
let dayBoundaryTimer: ReturnType<typeof setTimeout> | undefined

function updateToday() {
  clearTimeout(dayBoundaryTimer)
  const now = new Date()
  today.value = now

  // Local midnight accounts for days shortened or lengthened by DST.
  const midnight = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() + 1,
  )
  dayBoundaryTimer = setTimeout(updateToday, midnight.getTime() - now.getTime())
}

function refreshWhenVisible() {
  if (document.visibilityState === 'visible') updateToday()
}

onMounted(() => {
  updateToday()
  document.addEventListener('visibilitychange', refreshWhenVisible)
})

onBeforeUnmount(() => {
  clearTimeout(dayBoundaryTimer)
  document.removeEventListener('visibilitychange', refreshWhenVisible)
})

const projectFilterOptions = computed(() =>
  [...props.projects]
    .map((item) => ({
      title: item.project_name || item.jira_project_key,
      value: item.project_id,
    }))
    .sort((a, b) => a.title.localeCompare(b.title)),
)

const projectName = computed(
  () =>
    props.project?.project_name ||
    props.project?.jira_project_key ||
    (props.loading ? 'Loading project...' : 'Project unavailable'),
)

const countdownDays = computed(() =>
  projectDaysUntil(goLiveDate.value, today.value),
)

const countdownTitle = computed(() => {
  const days = countdownDays.value
  if (days === null) return 'T-—'
  if (days === 0) return 'T-0'
  return days > 0 ? `T−${days}` : `T+${Math.abs(days)}`
})

const countdownSubtitle = computed(() => {
  const days = countdownDays.value
  if (days === null) return 'Choose a go-live date'
  if (days === 0) return 'Go-live is today'
  if (days > 0) return `${days} days to go-live`
  return `${Math.abs(days)} days since go-live`
})
</script>

<template>
  <div class="project-card">
    <header class="project-header">
      <div class="project-heading">
        <p class="project-context">Projects / Plan</p>
        <h2>{{ projectName }}</h2>
      </div>
      <div class="component-placement">
        <div class="control-group">
          <label id="project-filter-label">Project</label>
          <UniProjectsFilter
            v-model="selectedProjectId"
            :items="projectFilterOptions"
            label=""
            aria-labelledby="project-filter-label"
            theme="dark"
            class="project-filter"
          />
        </div>
        <div class="control-group">
          <label for="go-live-date">Go-live (T-0)</label>
          <v-text-field
            id="go-live-date"
            :model-value="goLiveDate"
            @update:model-value="goLiveDate = $event ?? ''"
            :readonly="!auth.isAdmin"
            type="date"
            variant="outlined"
            density="compact"
            hide-details
            theme="dark"
            class="go-live-date"
          />
        </div>
      </div>
      <div class="countdown" aria-live="polite">
        <div class="countdown-title">
          <template v-if="countdownDays === null">
            T−<v-icon
              icon="mdi-help-circle-outline"
              size="1em"
              class="unknown-days"
              aria-hidden="true"
            />
          </template>
          <template v-else>{{ countdownTitle }}</template>
        </div>
        <div class="countdown-subtitle">{{ countdownSubtitle }}</div>
      </div>
    </header>
    <UniErrorRetry
      v-if="error"
      :message="error"
      :loading="loading"
      inline
      @retry="emit('retry')"
    />
  </div>
</template>

<style scoped>
.project-card {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
  gap: 18px;
  color: #eef7ff;
}

/* Arrange the project title, controls, and countdown in the header card. */
.project-header {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 1.55fr) minmax(160px, 1fr);
  align-items: center;
  gap: 20px;
  padding: 20px 24px;
  border: 1px solid #3b5684;
  border-radius: 12px;
  background: linear-gradient(135deg, #243b61, #203354);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.1);
}

/* Allow the project title area to shrink within the header grid. */
.project-heading {
  min-width: 0;
}

/* Style the small Projects / Plan label above the project name. */
.project-context {
  margin: 0 0 8px;
  color: #a6bbd8;
  font-size: 14px;
}

/* Scale the project name with the viewport and wrap long names. */
.project-heading h2 {
  margin: 0;
  font-size: clamp(20px, 1.6vw, 28px);
  line-height: 1.2;
  overflow-wrap: anywhere;
}

/* Place the project selector beside the go-live date field. */
.component-placement {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 160px;
  align-items: start;
  gap: 16px;
  min-width: 0;
}

/* Allow each labeled header control to fit narrow grid columns. */
.control-group {
  min-width: 0;
}

/* Give header controls compact uppercase labels with space below. */
.control-group > label {
  display: block;
  margin-bottom: 6px;
  color: #a6bbd8;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

/* Keep both header fields within the width of their control groups. */
.project-filter,
.go-live-date {
  min-width: 0;
  width: 100%;
  max-width: 100%;
}

/* Apply compact sizing, padding, and dark backgrounds to header fields. */
.control-group :deep(.v-field) {
  border-radius: 8px;
  background: #142037;
  font-size: 14px;
  --v-input-control-height: 36px;
  --v-field-input-padding-top: 8px;
  --v-field-input-padding-bottom: 8px;
  --v-field-padding-start: 12px;
  --v-field-padding-end: 10px;
}

/* Keep the editable area of each header field at least 36px tall. */
.control-group :deep(.v-field__input) {
  min-height: 36px;
}

/* Size icons inside the compact header fields. */
.control-group :deep(.v-field .v-icon) {
  font-size: 18px;
}

/* Align the go-live countdown with the right side of the header. */
.countdown {
  min-width: 0;
  text-align: right;
}

/* Emphasize the countdown value and align its text with the unknown-date icon. */
.countdown-title {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  color: #f5c75e;
  font-size: clamp(36px, 3vw, 52px);
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
}

/* Style the explanatory text below the countdown value. */
.countdown-subtitle {
  margin-top: 8px;
  color: #a6bbd8;
  font-size: 14px;
  line-height: 1.4;
}

/* Keep the missing-date icon visible and aligned beside the T-minus prefix. */
.unknown-days {
  display: inline-flex;
  align-items: center;
  margin-left: 0.15em;
  color: inherit;
  flex-shrink: 0;
  opacity: 1;
}

/* Reflow the header for tablet and smaller desktop widths. */
@media (max-width: 1100px) {
  /* Keep the project title and countdown on a two-column first row. */
  .project-header {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 16px;
  }

  /* Move the header controls to a full-width second row. */
  .component-placement {
    grid-column: 1 / -1;
    grid-row: 2;
  }

  /* Keep the countdown in the upper-right header cell. */
  .countdown {
    grid-column: 2;
    grid-row: 1;
  }
}

/* Stack header content on phone-sized screens. */
@media (max-width: 600px) {
  /* Use a single header column and reduce its outer padding. */
  .project-header {
    grid-template-columns: minmax(0, 1fr);
    padding: 16px;
  }

  /* Stack the project selector and date field vertically. */
  .component-placement {
    grid-template-columns: minmax(0, 1fr);
    grid-column: 1;
    grid-row: auto;
    gap: 12px;
  }

  /* Place the countdown in the normal single-column flow, aligned left. */
  .countdown {
    grid-column: 1;
    grid-row: auto;
    text-align: left;
  }

  /* Align the countdown value and icon with the left edge on phones. */
  .countdown-title {
    justify-content: flex-start;
  }
}
</style>
