import { getApiErrorMessage } from '../Universal/api-errors'

type ApiErrorResponse = {
  response?: {
    status?: number
  }
}

const ADMIN_ERROR_MESSAGES: Record<number, string> = {
  400: 'Some user details are invalid.',
  401: 'Your session has expired. Please sign in again.',
  403: 'You do not have permission to perform this action.',
  404: 'That user could not be found.',
  409: 'That change conflicts with an existing user record.',
  422: 'Some user details are invalid.',
  429: 'Too many requests. Please wait and try again.',
  500: 'Something went wrong. Please try again later.',
  502: 'Something went wrong. Please try again later.',
  503: 'Something went wrong. Please try again later.',
}

export const getAdminErrorMessage = (
  err: unknown,
  fallback: string,
): string => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  const status = (err as ApiErrorResponse | null | undefined)?.response?.status

  if (typeof status === 'number') {
    const mappedMessage = ADMIN_ERROR_MESSAGES[status]
    if (mappedMessage) {
      return mappedMessage
    }
  }

  if (typeof status === 'number' && status >= 500) {
    return ADMIN_ERROR_MESSAGES[500] ?? fallback
  }

  return fallback
}
