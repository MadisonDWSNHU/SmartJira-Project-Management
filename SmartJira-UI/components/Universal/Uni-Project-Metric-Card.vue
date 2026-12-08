<script setup lang="ts">
import ProjectProgressDialog from '~/components/HomeAllProjects/ProjectProgressDialog.vue'
import { computed, ref } from 'vue'
import type { OverviewProject } from '~/services/projects'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'
import { getProjectHealth } from '~/utils/HomeIndividualProject/individualProjectOverview'

const props = defineProps<{ project: OverviewProject }>()
const detailsOpen = ref(false)
const health = computed(() => getProjectHealth(props.project.project_health))
</script>

<template>
  <article class="project-card">
    <v-btn
      class="view-project-button"
      icon="mdi-eye"
      variant="text"
      size="medium"
      :aria-label="`View details for ${project.project_name || project.jira_project_key || 'project'}`"
      aria-haspopup="dialog"
      @click="detailsOpen = true"
    />
    <header class="project-heading">
      <span class="project-icon" aria-hidden="true"
        ><v-icon icon="mdi-sync" size="26"
      /></span>
      <div class="project-identity">
        <UniTooltip
          :text="
            project.project_name ||
            project.jira_project_key ||
            'Unnamed project'
          "
        >
          <template #activator="{ props: tooltipProps }">
            <h2 v-bind="tooltipProps" tabindex="0">
              {{
                project.project_name ||
                project.jira_project_key ||
                'Unnamed project'
              }}
            </h2>
          </template>
        </UniTooltip>
        <UniTooltip
          text="More open tasks exist than completed."
          :disabled="health?.tone !== 'red'"
        >
          <template #activator="{ props: tooltipProps }">
            <p
              v-bind="tooltipProps"
              class="project-health"
              :class="health?.tone ?? 'unknown'"
              role="status"
              :aria-label="`Project health: ${health?.label ?? 'Status unavailable'}`"
              :tabindex="health?.tone === 'red' ? 0 : undefined"
            >
              <span class="health-dot" aria-hidden="true" />
              {{ health?.label ?? 'Status unavailable' }}
            </p>
          </template>
        </UniTooltip>
      </div>
    </header>
    <ProjectProgressDialog v-model="detailsOpen" :project="project" />
  </article>
</template>

<style scoped>
.project-card {
  position: relative;
  min-width: 0;
  padding: 16px;
  border: 1px solid #294760;
  border-radius: 10px;
  background: linear-gradient(
    135deg,
    rgba(12, 31, 51, 0.96),
    rgba(10, 28, 47, 0.9)
  );
  color: #f3f6ff;
}

.view-project-button {
  position: absolute;
  top: 8px;
  right: 8px;
  color: #99b6d6;
}

.view-project-button:hover {
  color: #2da9fa;
}

.project-heading {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding-right: 30px;
}

.project-icon {
  display: flex;
  flex-shrink: 0;
  color: #2da9fa;
}

.project-identity {
  min-width: 0;
}

.project-heading h2 {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.project-health {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  /* margin: 12px 0 0; */
  position: absolute;
  right: 8px;
  bottom: 2px;
  padding: 5px 10px;
  border: 1px solid;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
}

.health-dot {
  width: 10px;
  height: 10px;
  flex-shrink: 0;
  border-radius: 50%;
  background: currentColor;
}

.project-health.green {
  color: #96edb4;
  background: rgba(85, 203, 128, 0.12);
  border-color: rgba(133, 226, 166, 0.35);
}

.project-health.yellow {
  color: #facc15;
  background: rgba(250, 204, 21, 0.12);
  border-color: rgba(250, 204, 21, 0.4);
}

.project-health.red {
  color: #ff8a8a;
  background: rgba(247, 107, 107, 0.12);
  border-color: rgba(247, 145, 145, 0.35);
}

.project-health.unknown {
  color: #99b6d6;
  background: rgba(153, 182, 214, 0.08);
  border-color: rgba(153, 182, 214, 0.25);
}

@media (max-width: 480px) {
  .project-card {
    padding: 14px;
  }
}
</style>
