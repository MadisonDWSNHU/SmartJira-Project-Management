import { computed, inject, provide, reactive, type InjectionKey } from 'vue'

type ProjectDialogState = {
  daysBack: number
  chartType: 'progress' | 'duration'
}

const projectDialogStateKey: InjectionKey<Map<number, ProjectDialogState>> =
  Symbol('project-dialog-state')

/** Keep each project's selections only for the lifetime of the Home page. */
export function provideProjectDialogState() {
  provide(projectDialogStateKey, new Map())
}

export function useProjectDialogState(projectId: () => number) {
  const states = inject(projectDialogStateKey, new Map())
  const state = computed(() => {
    const id = projectId()
    let selection = states.get(id)
    if (!selection) {
      selection = reactive<ProjectDialogState>({
        daysBack: 5,
        chartType: 'progress',
      })
      states.set(id, selection)
    }
    return selection
  })

  return {
    daysBack: computed({
      get: () => state.value.daysBack,
      set: (value: number) => (state.value.daysBack = value),
    }),
    chartType: computed({
      get: () => state.value.chartType,
      set: (value: ProjectDialogState['chartType']) =>
        (state.value.chartType = value),
    }),
  }
}
