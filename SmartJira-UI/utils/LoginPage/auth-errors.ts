import { getApiErrorMessage } from '../Universal/api-errors'

type ApiErrorResponse = {
  response?: {
    status?: number
    headers?: Record<string, unknown>
  }
}

const getStatus = (err: unknown) =>
  (err as ApiErrorResponse | null | undefined)?.response?.status

export const getRateLimitMessage = (err: unknown, fallback: string): string => {
  const value = (err as ApiErrorResponse | null | undefined)?.response
    ?.headers?.['retry-after']
  if (value === undefined || value === null || value === '') return fallback
  const seconds = Number(value)
  const delay = Number.isFinite(seconds)
    ? seconds
    : (Date.parse(String(value)) - Date.now()) / 1000
  if (!Number.isFinite(delay) || delay <= 0) return fallback
  return `Too many attempts. Please try again later.`
}

export const getLoginErrorMessage = (err: unknown): string => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  switch (getStatus(err)) {
    case 401:
      return 'Invalid username/email or password.'
    case 422:
      return 'Please check your sign-in details and try again.'
    case 429:
      return getRateLimitMessage(
        err,
        'Too many sign-in attempts. Please wait and try again.',
      )
    case 500:
    case 502:
    case 503:
      return 'Sign-in is unavailable right now. Please try again later.'
    default:
      return 'Unable to sign in right now. Please try again.'
  }
}

export const getRegisterErrorMessage = (err: unknown): string => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  switch (getStatus(err)) {
    case 400:
    case 409:
      return 'An account with those details already exists.'
    case 422:
      return 'Please check the account details and try again.'
    case 429:
      return 'Too many requests. Please wait and try again.'
    case 500:
    case 502:
    case 503:
      return 'Account creation is unavailable right now. Please try again later.'
    default:
      return 'Unable to create the account right now. Please try again.'
  }
}

export const getUsernameErrorMessage = (err: unknown): string => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  switch (getStatus(err)) {
    case 400:
    case 422:
      return 'That username could not be updated.'
    case 401:
      return 'Your session has expired. Please sign in again.'
    case 403:
      return 'You do not have permission to update this username.'
    case 409:
      return 'That username is already in use.'
    case 429:
      return 'Too many requests. Please wait and try again.'
    case 500:
    case 502:
    case 503:
      return 'Username update is unavailable right now. Please try again later.'
    default:
      return 'Unable to update username right now. Please try again.'
  }
}
