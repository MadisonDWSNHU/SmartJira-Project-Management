<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import UniProjectMetricCard from '~/components/Universal/Uni-Project-Metric-Card.vue'
import { computed } from 'vue'
import type { OverviewProject } from '~/services/projects'
import { scrollPageOutsideScrollbar } from '~/utils/Universal/pageWheelScroll'

const props = defineProps<{
  projects: OverviewProject[]
  loading?: boolean
  error?: string
}>()
const emit = defineEmits<{
  (event: 'retry'): void
}>()
const sortedProjects = computed(() =>
  [...props.projects].sort((a, b) =>
    (a.project_name || a.jira_project_key || '').localeCompare(
      b.project_name || b.jira_project_key || '',
    ),
  ),
)
</script>

<template>
  <section
    class="project-progress"
    aria-label="Jira project progress"
    :aria-busy="loading"
  >
    <UniErrorRetry
      v-if="error && projects.length"
      :message="error"
      :loading="loading"
      inline
      @retry="emit('retry')"
    />
    <div v-if="loading" class="project-placeholder">
      <UniLoading size="32" label="Loading project progress" />
      <span>Loading project progress…</span>
    </div>
    <div v-else-if="error && !projects.length" class="project-placeholder">
      <UniErrorRetry
        :message="error"
        :loading="loading"
        @retry="emit('retry')"
      />
    </div>
    <div v-else-if="!error && !projects.length" class="project-placeholder">
      No projects found for the overview.
    </div>
    <div
      v-if="projects.length"
      v-show="!loading"
      class="project-grid"
      role="region"
      aria-label="Project cards, use the scrollbar to see more projects"
      tabindex="0"
      @wheel="scrollPageOutsideScrollbar"
    >
      <UniProjectMetricCard
        v-for="project in sortedProjects"
        :key="project.id"
        :project="project"
      />
    </div>
  </section>
</template>

<style scoped>
.project-progress {
  margin-bottom: 1.2rem;
}

.project-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 420px));
  grid-auto-rows: var(--project-card-row-height, 116px);
  align-items: stretch;
  gap: var(--project-card-gap, 12px);
  height: var(--project-cards-height, 372px);
  overflow-y: auto;
  scrollbar-gutter: stable;
  scrollbar-width: auto;
  scrollbar-color: #8ecbf5 #102f47;
  padding-right: 4px;
}

.project-grid:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: 3px;
}

@media (max-width: 1000px) {
  .project-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 600px) {
  .project-grid {
    grid-template-columns: 1fr;
  }
}

.project-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  height: var(--project-cards-height, 372px);
  border: 1px solid #294760;
  border-radius: 10px;
  color: #b4ccee;
  background: #0c1f33;
}
</style>
