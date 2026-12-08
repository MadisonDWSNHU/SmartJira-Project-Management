<script setup lang="ts">
import type { OverallChartData } from '@/utils/Projects/overallHistory'
import UniViewTasksIcon from '~/components/Universal/Uni-View-Tasks-Icon.vue'
import { navigateTo } from '#app'

function openTask(projectId: number, taskId: string) {
  return navigateTo(taskLink(projectId, [taskId]))
}

const expanded = defineModel<boolean>('expanded', { default: true })
const emit = defineEmits<{
  (event: 'select-project', projectId: number): void
}>()

const props = defineProps<{
  history: OverallChartData
  projectNames: Record<number, string>
  range: number
}>()

const formatDate = (day: string) =>
  new Date(`${day}T00:00:00`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
const formatTimestamp = (timestamp: string) =>
  new Date(timestamp).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    second: '2-digit',
    timeZoneName: 'short',
  })
const taskLink = (projectId: number, ids: string[]) => ({
  path: '/tasks',
  query: {
    project_id: String(projectId),
    added_task_ids: ids.length ? ids.join(',') : undefined,
  },
})
</script>

<template>
  <details class="history-additions" :open="expanded">
    <summary class="additions-toggle" @click.prevent="expanded = !expanded">
      <span>Projects and Tasks added</span>
      <v-icon
        class="additions-chevron"
        icon="mdi-chevron-down"
        size="20"
        aria-hidden="true"
      />
    </summary>
    <div class="additions-content">
      <div class="addition-group">
        <h4>
          <v-icon
            icon="mdi-folder-plus-outline"
            size="19"
            aria-hidden="true"
          />Projects added
        </h4>
        <ul v-if="history.projectAdditions.length" class="addition-list">
          <li
            v-for="addition in history.projectAdditions"
            :key="`${addition.day}:${addition.projectId}`"
            class="addition-row"
          >
            <div class="project-details">
              <v-icon
                icon="mdi-file-check-outline"
                size="20"
                aria-hidden="true"
              />
              <button
                type="button"
                class="name-button project-name"
                @click="emit('select-project', addition.projectId)"
              >
                {{
                  projectNames[addition.projectId] ||
                  `Project ${addition.projectId}`
                }}
              </button>
            </div>
            <time :datetime="addition.day">{{ formatDate(addition.day) }}</time>
          </li>
        </ul>
        <p v-else class="empty-additions">No projects added in this range.</p>
      </div>

      <div class="addition-group">
        <h4>
          <v-icon icon="mdi-playlist-plus" size="20" aria-hidden="true" />Tasks
          added
        </h4>
        <ul v-if="history.taskAdditions.length" class="addition-list">
          <li
            v-for="addition in history.taskAdditions"
            :key="addition.projectId"
            class="addition-row task-addition"
          >
            <div class="project-details">
              <v-icon
                icon="mdi-file-check-outline"
                size="20"
                aria-hidden="true"
              />
              <button
                type="button"
                class="name-button project-name"
                @click="emit('select-project', addition.projectId)"
              >
                {{
                  projectNames[addition.projectId] ||
                  `Project ${addition.projectId}`
                }}
              </button>
            </div>
            <UniViewTasksIcon
              :to="taskLink(addition.projectId, addition.taskIds)"
              :ariaLabel="`View ${addition.taskIds.length ? 'added ' : ''}tasks for ${projectNames[addition.projectId] || `project ${addition.projectId}`}`"
            >
              {{ addition.taskIds.length ? 'View added tasks' : 'View tasks' }}
            </UniViewTasksIcon>
            <div v-if="addition.tasks.length" class="task-details">
              <div
                v-for="task in addition.tasks"
                :key="task.taskId"
                class="task-detail"
              >
                <button
                  type="button"
                  class="name-button task-name"
                  @click="openTask(addition.projectId, task.taskId)"
                >
                  {{ task.taskName }}
                </button>
                <span class="task-timestamp">
                  <v-icon
                    icon="mdi-clock-outline"
                    size="16"
                    aria-hidden="true"
                  />
                  <time :datetime="task.timestamp">{{
                    formatTimestamp(task.timestamp)
                  }}</time>
                </span>
              </div>
            </div>
          </li>
        </ul>
        <p v-else class="empty-additions">No tasks added in this range.</p>
      </div>
    </div>
  </details>
</template>

<style scoped>
.history-additions {
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid rgba(142, 203, 245, 0.18);
}

.additions-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 4px 0;
  color: #b9dcf6;
  cursor: pointer;
  list-style: none;
  font-size: 0.875rem;
  font-weight: 700;
}
.additions-toggle::-webkit-details-marker {
  display: none;
}
.additions-toggle:focus-visible {
  outline: 2px solid #8ecbf5;
  outline-offset: 4px;
  border-radius: 4px;
}
.additions-chevron {
  transition: transform 0.15s ease;
}
.history-additions[open] > .additions-toggle .additions-chevron {
  transform: rotate(180deg);
}
.additions-content {
  display: grid;
  gap: 20px;
  padding-top: 16px;
}

.addition-group h4 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 10px;
  font-size: 0.875rem;
  font-weight: 700;
}

.addition-group:first-child h4 {
  color: #f2c25e;
}
.addition-group:last-child h4 {
  color: #52dfc5;
}
.addition-list {
  display: grid;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}
.addition-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  background: rgba(7, 30, 51, 0.3);
  border: 1px solid rgba(142, 203, 245, 0.12);
  border-radius: 8px;
  font-size: 0.8125rem;
}
.addition-row time {
  flex-shrink: 0;
  color: #aac8df;
}
.task-addition {
  flex-wrap: wrap;
}
.task-details {
  flex: 0 0 100%;
  display: grid;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid rgba(142, 203, 245, 0.12);
}
.task-detail {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 15rem;
  align-items: center;
  gap: 8px;
  color: #aac8df;
}
.task-timestamp {
  display: grid;
  grid-template-columns: 16px minmax(0, 1fr);
  align-items: center;
  gap: 8px;
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.task-name {
  color: #eef7ff;
  overflow-wrap: anywhere;
}
.project-details {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  min-width: 0;
}
.project-details > .v-icon {
  flex-shrink: 0;
  color: #8ecbf5;
}
.project-name {
  overflow-wrap: anywhere;
}
.name-button {
  min-width: 0;
  padding: 0;
  border: none;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}
.name-button:hover {
  color: #8ecbf5;
}
.name-button:focus-visible {
  outline: 2px solid #8ecbf5;
  outline-offset: 3px;
  border-radius: 2px;
}
.empty-additions {
  margin: 0;
  color: #aac8df;
  font-size: 0.8125rem;
}
@media (max-width: 500px) {
  .task-addition {
    flex-wrap: wrap;
  }
  .project-details {
    flex-basis: 70%;
  }
  .view-tasks-btn {
    margin-left: auto;
  }
  .task-detail {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
  }
  .task-timestamp {
    font-size: 0.75rem;
  }
}
</style>
