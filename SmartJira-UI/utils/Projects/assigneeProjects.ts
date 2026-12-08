import type { OverviewProject } from '~/services/projects'

export type AssigneeProjects = {
  key: string
  name: string
  initials: string
  projects: { id: number; name: string }[]
}

const excludedAssignees = new Set([
  'jeremiah gazsi',
  'former user',
  'anthony tast',
])

export function isExcludedAssignee(name: string): boolean {
  return excludedAssignees.has(
    name.trim().replace(/\s+/g, ' ').toLocaleLowerCase(),
  )
}

export function groupProjectsByAssignee(
  projects: OverviewProject[],
): AssigneeProjects[] {
  const groups = new Map<
    string,
    { name: string; projects: Map<number, { id: number; name: string }> }
  >()
  for (const project of projects) {
    for (const rawName of project.assignees ?? []) {
      const name = rawName.trim().replace(/\s+/g, ' ')
      if (!name) continue
      const key = name.toLocaleLowerCase()
      if (isExcludedAssignee(name)) continue
      let group = groups.get(key)
      if (!group) {
        group = { name, projects: new Map() }
        groups.set(key, group)
      }
      group.projects.set(project.project_id, {
        id: project.project_id,
        name: project.project_name || project.jira_project_key,
      })
    }
  }
  return [...groups]
    .map(([key, group]) => {
      const names = group.name.split(' ')
      const firstInitial = Array.from(names[0] ?? '')[0] ?? ''
      const lastInitial =
        names.length > 1 ? (Array.from(names.at(-1) ?? '')[0] ?? '') : ''
      const initials = (firstInitial + lastInitial).toLocaleUpperCase()
      return {
        key,
        name: group.name,
        initials,
        projects: [...group.projects.values()].sort((a, b) =>
          a.name.localeCompare(b.name),
        ),
      }
    })
    .sort((a, b) => a.name.localeCompare(b.name))
}
