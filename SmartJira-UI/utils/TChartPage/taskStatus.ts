import { UniColors } from '~/utils/Universal/colors'

export function getTaskStatus(value: unknown) {
  const raw = String(value ?? '').trim()

  if (!raw) return null

  if (raw === 'in_progress') {
    return {
      key: 'in-progress',
      label: 'In Progress',
      color: UniColors['Uni-In-Progress'],
    }
  }
  if (raw === 'completed') {
    return {
      key: 'completed',
      label: 'Completed',
      color: UniColors['Uni-Completed'],
    }
  }
  if (raw === 'blocked') {
    return { key: 'blocked', label: 'Blocked', color: UniColors['Uni-Blocked'] }
  }
  if (raw === 'cancelled') {
    return {
      key: 'cancelled',
      label: 'Cancelled',
      color: UniColors['Uni-Cancelled'],
    }
  }
  if (raw === 'open') {
    return { key: 'open', label: 'Open', color: UniColors['Uni-Open'] }
  }

  return { key: 'unknown', label: raw, color: '#9e9e9e' }
}
