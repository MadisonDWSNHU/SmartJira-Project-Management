<script setup lang="ts">
import UniLoading from '~/components/Universal/Uni-loading.vue'
import UniErrorRetry from '~/components/Universal/Uni-Error-Retry.vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getProjectTaskWeights, type TaskWeightItem } from '~/services/tasks'
import { useSyncRefresh } from '~/composables/useSyncRefresh'

const props = defineProps<{ projectId: number }>()
const tasks = ref<TaskWeightItem[]>([])
const loading = ref(true)
const error = ref('')
const search = ref('')
const sort = ref('difference')
const selectedId = ref<number | null>(null)
let requestVersion = 0

async function loadWeights() {
  const version = ++requestVersion
  loading.value = true
  error.value = ''
  try {
    const response = await getProjectTaskWeights(props.projectId)
    if (version === requestVersion) tasks.value = response.tasks ?? []
  } catch {
    if (version === requestVersion)
      error.value = 'Unable to load project task weights.'
    return false
  } finally {
    if (version === requestVersion) loading.value = false
  }
}
onMounted(loadWeights)
useSyncRefresh(loadWeights)
watch(
  () => props.projectId,
  () => {
    tasks.value = []
    selectedId.value = null
    search.value = ''
    void loadWeights()
  },
)
onBeforeUnmount(() => {
  requestVersion++
})

const finite = (value: number | null): value is number =>
  typeof value === 'number' && Number.isFinite(value)
const name = (task: TaskWeightItem) => task.task_name || `Task ${task.task_id}`
const percent = (value: number | null) =>
  finite(value) ? `${value.toFixed(2)}%` : '--'
const variance = (value: number | null) =>
  finite(value) ? `${value > 0 ? '+' : ''}${value.toFixed(2)}` : '--'
const visibleTasks = computed(() => {
  const query = search.value.trim().toLocaleLowerCase()
  return tasks.value
    .filter((task) => name(task).toLocaleLowerCase().includes(query))
    .sort((a, b) => {
      if (sort.value === 'name') return name(a).localeCompare(name(b))
      const score = (task: TaskWeightItem) => {
        const value =
          sort.value === 'actual'
            ? task.actual_weight_percent
            : sort.value === 'planned'
              ? task.planned_weight_percent
              : task.weight_variance_percent
        return finite(value)
          ? sort.value === 'difference'
            ? Math.abs(value)
            : value
          : -Infinity
      }
      return score(b) - score(a) || name(a).localeCompare(name(b))
    })
})
const selected = computed(
  () =>
    visibleTasks.value.find((task) => task.task_id === selectedId.value) ??
    visibleTasks.value[0] ??
    null,
)
const axisMaximum = computed(() => {
  const maximum = tasks.value.reduce(
    (max, task) =>
      Math.max(
        max,
        finite(task.planned_weight_percent) ? task.planned_weight_percent : 0,
        finite(task.actual_weight_percent) ? task.actual_weight_percent : 0,
      ),
    0,
  )
  if (!maximum) return 1
  const rawStep = (maximum * 1.15) / 4
  const magnitude = 10 ** Math.floor(Math.log10(rawStep))
  const step =
    ([1, 2, 5, 10].find((value) => value * magnitude >= rawStep) ?? 10) *
    magnitude
  return step * 4
})
const ticks = computed(() =>
  Array.from({ length: 5 }, (_, index) => (axisMaximum.value * index) / 4),
)
const position = (value: number | null) =>
  finite(value)
    ? Math.min(100, Math.max(0, (value / axisMaximum.value) * 100))
    : 0
const rowLabel = (task: TaskWeightItem) =>
  `${name(task)}: story-point share ${percent(task.planned_weight_percent)}, duration share ${percent(task.actual_weight_percent)}, share difference ${variance(task.weight_variance_percent)}`
</script>

<template>
  <section
    class="weight-panel"
    :aria-labelledby="`task-weight-title-${projectId}`"
    :aria-busy="loading"
  >
    <header class="weight-header">
      <h3 :id="`task-weight-title-${projectId}`">Task Weight Comparison</h3>
      <div class="weight-controls">
        <label class="search-control"
          ><v-icon icon="mdi-magnify" size="18" aria-hidden="true" /><input
            v-model="search"
            type="search"
            placeholder="Search tasks"
            aria-label="Search task weights"
        /></label>
        <label class="sort-control"
          ><span class="sr-only">Sort task weights</span
          ><select v-model="sort" aria-label="Sort task weights">
            <option value="difference">Largest difference</option>
            <option value="actual">Largest duration share</option>
            <option value="planned">Largest story-point share</option>
            <option value="name">Task name</option>
          </select></label
        >
      </div>
    </header>
    <div class="weight-summary">
      <div class="weight-legend">
        <span><i class="duration-key" aria-hidden="true" />Duration share</span
        ><span
          ><i class="planned-key" aria-hidden="true" />Story-point share</span
        >
      </div>
    </div>
    <div v-if="loading" class="weight-message">
      <UniLoading size="32" label="Loading task weights" />
    </div>
    <div v-else-if="error" class="weight-message">
      <UniErrorRetry :message="error" :loading="loading" @retry="loadWeights" />
    </div>
    <p v-else-if="!tasks.length" class="weight-message">
      No completed tasks are available for weight comparison.
    </p>
    <p v-else-if="!visibleTasks.length" class="weight-message">
      No tasks match your search.
    </p>
    <template v-else>
      <div
        class="weight-horizontal-scroll"
        tabindex="0"
        role="region"
        aria-label="Task weight comparison"
      >
        <div class="weight-chart">
          <div class="axis-row" aria-hidden="true">
            <span>Completed task</span>
            <div class="axis">
              <span class="axis-title">Share of project total (%)</span>
              <div class="axis-ticks">
                <span v-for="tick in ticks" :key="tick">{{
                  percent(tick)
                }}</span>
              </div>
            </div>
            <span class="variance-heading">Share difference</span>
          </div>
          <div
            class="weight-scroll"
            tabindex="0"
            role="region"
            aria-label="Scrollable task rows"
          >
            <button
              v-for="task in visibleTasks"
              :key="task.task_id"
              type="button"
              class="weight-row"
              :class="{ selected: selected?.task_id === task.task_id }"
              :aria-pressed="selected?.task_id === task.task_id"
              :aria-label="rowLabel(task)"
              @click="selectedId = task.task_id"
            >
              <span class="task-identity"
                ><strong>{{ name(task) }}</strong
                ><span
                  >{{ task.story_points ?? '--' }} story points &middot;
                  {{ task.actual_working_days ?? '--' }}
                  {{
                    task.actual_working_days === 1 ? 'weekday' : 'days'
                  }}</span
                ></span
              >
              <span class="task-plot" aria-hidden="true">
                <span class="plot-grid"
                  ><i
                    v-for="tick in ticks"
                    :key="tick"
                    :style="{ left: `${position(tick)}%` }"
                /></span>
                <span class="bar-track"
                  ><span
                    v-if="finite(task.actual_weight_percent)"
                    class="duration-bar"
                    :style="{
                      width: `${position(task.actual_weight_percent)}%`,
                    }"
                /></span>
                <span
                  class="actual-label"
                  :style="{
                    left: `clamp(0px, calc(${position(task.actual_weight_percent)}% + 10px), calc(100% - 84px))`,
                  }"
                  >{{ percent(task.actual_weight_percent) }}</span
                >
                <span
                  v-if="finite(task.planned_weight_percent)"
                  class="planned-marker"
                  :style="{ left: `${position(task.planned_weight_percent)}%` }"
                  ><span>{{ percent(task.planned_weight_percent) }}</span></span
                >
              </span>
              <span
                class="variance-badge"
                :class="{ over: (task.weight_variance_percent ?? 0) > 0 }"
                >{{ variance(task.weight_variance_percent) }}</span
              >
            </button>
          </div>
        </div>
      </div>
      <section
        v-if="selected"
        class="selected-task"
        aria-label="Selected task weight details"
      >
        <h4>{{ name(selected) }}</h4>
        <dl>
          <div>
            <dt>Story points</dt>
            <dd>{{ selected.story_points ?? '--' }}</dd>
          </div>
          <div>
            <dt>Day duration</dt>
            <dd>
              {{
                selected.actual_working_days === null
                  ? '--'
                  : `${selected.actual_working_days} days`
              }}
            </dd>
          </div>
          <div>
            <dt>Share difference</dt>
            <dd>{{ variance(selected.weight_variance_percent) }}</dd>
          </div>
        </dl>
      </section>
    </template>
    <footer>
      Completed tasks only; parent rows excluded. Duration counts Monday–Friday.
    </footer>
  </section>
</template>

<style scoped>
.weight-panel {
  min-width: 0;
  padding: 24px;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
  color: #eef7ff;
}

.weight-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 18px;
}

.weight-header h3 {
  margin: 0;
  font-size: 26px;
}

.weight-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.search-control,
.sort-control {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 42px;
  padding: 8px 12px;
  border: 0;
  border-radius: 7px;
  color: #b4ccee;
  background: rgba(45, 169, 250, 0.06);
  font-size: 15px;
}

.search-control input,
.sort-control select {
  border: 0;
  outline: none;
  box-shadow: none;
  background: transparent;
  font: inherit;
  color: #eef7ff;
}

.search-control input {
  width: 160px;
}

.search-control input::placeholder {
  color: #a0bfdf;
  opacity: 1;
}

.search-control input:focus-visible,
.sort-control select:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: 4px;
  border-radius: 3px;
}

.sort-control select {
  padding-right: 8px;
  cursor: pointer;
}

.sort-control option {
  background: #0a1c2f;
  color: #eef7ff;
}

.weight-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  margin: 22px 0;
  color: #b4ccee;
  font-size: 15px;
}

.weight-legend,
.weight-legend > span {
  display: flex;
  align-items: center;
  gap: 8px;
}

.weight-legend {
  gap: 24px;
}

.duration-key {
  width: 17px;
  height: 12px;
  border-radius: 3px;
  background: #48d7c5;
}

.planned-key {
  width: 4px;
  height: 20px;
  background: #f2b74f;
  box-shadow: 0 0 0 2px #0c1f33;
}

.weight-horizontal-scroll {
  overflow-x: auto;
  border: 1px solid #223d55;
  border-radius: 8px;
  scrollbar-width: thin;
  scrollbar-color: #365b78 #0a1c2f;
}

.weight-scroll {
  max-height: 444px;
  overflow-y: auto;
  overflow-x: hidden;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  scrollbar-color: #365b78 #0a1c2f;
}

.weight-horizontal-scroll:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: 3px;
}

.weight-scroll:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: -2px;
}

.weight-chart {
  min-width: 900px;
}

.axis-row,
.weight-row {
  display: grid;
  grid-template-columns: minmax(210px, 0.8fr) minmax(360px, 1.7fr) 160px;
  align-items: center;
  gap: 28px;
  padding: 18px 20px;
}

.axis-row {
  min-height: 96px;
  overflow-y: hidden;
  scrollbar-gutter: stable;
  scrollbar-width: thin;
  background: #0c1f33;
  border-bottom: 1px solid #294760;
  color: #b4ccee;
  font-size: 15px;
}

.axis-title {
  display: block;
  text-align: center;
  margin-bottom: 14px;
}

.axis-ticks {
  display: flex;
  justify-content: space-between;
}

.axis-ticks > span {
  width: 0;
  display: flex;
  justify-content: center;
  white-space: nowrap;
}

.variance-heading {
  text-align: right;
}

.weight-row {
  width: 100%;
  min-height: 132px;
  border: 0;
  border-bottom: 1px solid rgba(41, 71, 96, 0.5);
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.weight-row:hover,
.weight-row.selected {
  background: rgba(45, 169, 250, 0.055);
}

.weight-row:focus-visible {
  outline: 2px solid #2da9fa;
  outline-offset: -3px;
}

.task-identity {
  min-width: 0;
}

.task-identity strong {
  display: block;
  overflow-wrap: anywhere;
  font-size: 18px;
  line-height: 1.5;
}

.task-identity > span {
  display: block;
  margin-top: 6px;
  font-size: 15px;
  color: #b4ccee;
}

.task-plot {
  position: relative;
  display: block;
  height: 88px;
}

.plot-grid {
  position: absolute;
  inset: 0;
}

.plot-grid i {
  position: absolute;
  top: -14px;
  bottom: -14px;
  width: 1px;
  background: rgba(160, 191, 223, 0.08);
}

.bar-track {
  position: absolute;
  left: 0;
  right: 0;
  top: 30px;
  height: 24px;
  border-radius: 5px;
  background: rgba(45, 169, 250, 0.08);
}

.duration-bar {
  display: block;
  height: 100%;
  border-radius: 5px;
  background: linear-gradient(90deg, #1caeab, #48d7c5);
}

.actual-label {
  position: absolute;
  top: 64px;
  z-index: 1;
  padding: 1px 4px;
  border-radius: 3px;
  background: #0c1f33;
  color: #b5fff2;
  white-space: nowrap;
  font-size: 16px;
  line-height: 20px;
  font-weight: 600;
}

.planned-marker {
  position: absolute;
  top: 25px;
  z-index: 2;
  height: 34px;
  width: 4px;
  transform: translateX(-50%);
  background: #f2b74f;
  box-shadow: 0 0 0 3px #0c1f33;
}

.planned-marker > span {
  position: absolute;
  bottom: 39px;
  left: 50%;
  transform: translateX(-50%);
  padding: 2px 5px;
  border-radius: 3px;
  background: #0c1f33;
  color: #f2c25e;
  white-space: nowrap;
  font-size: 16px;
  font-weight: 600;
}

.variance-badge {
  justify-self: end;
  padding: 10px 14px;
  border: 1px solid rgba(104, 233, 176, 0.18);
  border-radius: 7px;
  color: #96edb4;
  background: rgba(104, 233, 176, 0.07);
  font-size: 16px;
  font-weight: 600;
  white-space: nowrap;
}

.variance-badge.over {
  color: #ff6b78;
  border-color: rgba(255, 107, 120, 0.3);
  background: rgba(255, 107, 120, 0.1);
}

.selected-task {
  margin-top: 20px;
  padding: 20px;
  border: 1px solid #294760;
  border-radius: 8px;
  background: rgba(45, 169, 250, 0.035);
}

.selected-task h4 {
  margin: 0 0 18px;
  font-size: 20px;
  overflow-wrap: anywhere;
}

.selected-task dl {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin: 0;
}

.selected-task dl > div + div {
  padding-left: 24px;
  border-left: 1px solid #294760;
}

.selected-task dt {
  color: #b4ccee;
  font-size: 15px;
}

.selected-task dd {
  margin: 6px 0 0;
  font-size: 28px;
  font-weight: 600;
}

.weight-message {
  min-height: 260px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #a0bfdf;
  font-size: 14px;
}

.weight-panel footer {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 24px;
  margin-top: 18px;
  font-size: 14px;
  line-height: 1.7;
  color: #a0bfdf;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

@media (max-width: 700px) {
  .weight-panel {
    padding: 18px;
  }

  .weight-header h3 {
    font-size: 20px;
  }

  .selected-task {
    padding: 16px;
  }

  .selected-task dl {
    grid-template-columns: 1fr;
  }

  .selected-task dl > div + div {
    padding: 12px 0 0;
    border-left: 0;
    border-top: 1px solid #294760;
  }
}
</style>
