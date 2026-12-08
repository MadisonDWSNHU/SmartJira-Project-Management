<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, ref, useId } from 'vue'
import type { OverviewProject } from '~/services/projects'
import { groupProjectsByAssignee } from '~/utils/Projects/assigneeProjects'
import { scrollPageOutsideScrollbar } from '~/utils/Universal/pageWheelScroll'

const componentId = useId()
const props = defineProps<{
  projects: OverviewProject[]
  loading?: boolean
  error?: string
}>()
const emit = defineEmits<{ (event: 'retry'): void }>()
const assignees = computed(() => groupProjectsByAssignee(props.projects))
const expanded = ref(new Set<string>())

function toggleProjects(key: string) {
  if (expanded.value.has(key)) expanded.value.delete(key)
  else expanded.value.add(key)
}

function avatarColor(name: string) {
  const colors = ['#73baff', '#91a7ff', '#c0a2ed', '#d4a5f5', '#e8a8d9']
  const hash = Array.from(name).reduce(
    (sum, letter) => sum + (letter.codePointAt(0) ?? 0),
    0,
  )
  return colors[hash % colors.length]
}
</script>

<template>
  <section
    class="assignee-panel"
    :aria-labelledby="`${componentId}-title`"
    :aria-busy="loading"
  >
    <header class="assignee-header">
      <div>
        <h3 :id="`${componentId}-title`">Assignees</h3>
        <p>Projects per person · All Jira projects</p>
      </div>
      <v-icon icon="mdi-account-group-outline" size="30" aria-hidden="true" />
    </header>

    <UniErrorRetry
      v-if="error && projects.length"
      :message="error"
      :loading="loading"
      inline
      @retry="emit('retry')"
    />

    <div v-if="loading" class="panel-message">
      <UniLoading size="24" label="Loading assignees" />
    </div>
    <div v-else-if="error && !projects.length" class="panel-message">
      <UniErrorRetry
        :message="error"
        :loading="loading"
        @retry="emit('retry')"
      />
    </div>
    <p v-else-if="!assignees.length" class="panel-message">
      No assignees found for these projects.
    </p>
    <ul
      v-else
      class="assignee-list"
      aria-label="Assignees and project counts, use the scrollbar to see more assignees"
      tabindex="0"
      @wheel="scrollPageOutsideScrollbar"
    >
      <li
        v-for="(person, index) in assignees"
        :key="person.key"
        class="assignee-item"
      >
        <div class="assignee-row">
          <span
            class="assignee-avatar"
            :style="{ color: avatarColor(person.key) }"
            aria-hidden="true"
            >{{ person.initials }}</span
          >
          <div class="assignee-name">
            <span>{{ person.name }}</span>
          </div>
          <button
            type="button"
            class="project-count"
            :aria-label="`${expanded.has(person.key) ? 'Hide' : 'Show'} ${person.projects.length} ${person.projects.length === 1 ? 'project' : 'projects'} for ${person.name}`"
            :aria-expanded="expanded.has(person.key)"
            :aria-controls="`${componentId}-projects-${index}`"
            @click="toggleProjects(person.key)"
          >
            {{ person.projects.length }}
            <v-icon
              icon="mdi-chevron-down"
              size="16"
              :class="{ rotated: expanded.has(person.key) }"
              aria-hidden="true"
            />
          </button>
        </div>
        <v-expand-transition>
          <div
            v-show="expanded.has(person.key)"
            :id="`${componentId}-projects-${index}`"
            class="assignee-projects"
          >
            <ul>
              <li v-for="project in person.projects" :key="project.id">
                <v-icon
                  icon="mdi-folder-outline"
                  size="14"
                  aria-hidden="true"
                /><span>{{ project.name }}</span>
              </li>
            </ul>
          </div>
        </v-expand-transition>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.assignee-panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: var(--project-cards-height, 372px);
  overflow: hidden;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
  color: #f3f6ff;
}

.assignee-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
  gap: 10px;
  padding: 14px 16px 10px;
  color: #99b6d6;
}

.assignee-header h3 {
  margin: 0;
  font-size: 18px;
  color: #f3f6ff;
}

.assignee-header p {
  margin: 3px 0 0;
  font-size: 14px;
}

.assignee-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  scrollbar-width: auto;
  scrollbar-color: #8ecbf5 #102f47;
  list-style: none;
  margin: 0;
  padding: 0 16px 8px;
}

.assignee-list:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: -2px;
}

.assignee-item + .assignee-item {
  border-top: 1px solid #223d55;
}

.assignee-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 0;
}

.assignee-avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border: 1px solid currentColor;
  border-radius: 50%;
  background: rgba(153, 182, 214, 0.08);
  font-size: 11px;
  font-weight: 700;
}

.assignee-name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  overflow-wrap: anywhere;
}

.project-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  gap: 4px;
  min-width: 48px;
  min-height: 32px;
  padding: 4px 6px;
  border: 1px solid #355f80;
  border-radius: 7px;
  background: rgba(45, 169, 250, 0.1);
  color: #b9e4ff;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.project-count:hover {
  background: rgba(45, 169, 250, 0.2);
}

.project-count:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: 2px;
}

.project-count .v-icon {
  transition: transform 180ms ease;
}

.project-count .rotated {
  transform: rotate(180deg);
}

.assignee-projects {
  padding: 0 0 10px 42px;
}

.assignee-projects ul {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.assignee-projects li {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12px;
  color: #b4ccee;
  overflow-wrap: anywhere;
}

.assignee-projects .v-icon {
  margin-top: 2px;
  flex-shrink: 0;
}

.panel-message {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  margin: 0;
  padding: 12px 16px;
  color: #99b6d6;
  text-align: center;
  font-size: 12px;
}
</style>
