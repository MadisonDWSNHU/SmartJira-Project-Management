type ApiError = {
  response?: { data?: unknown }
}

// FastAPI HTTPExceptions use a string detail; request validation uses a list.
export const getApiErrorMessage = (
  error: unknown,
  fallback: string,
): string => {
  const data = (error as ApiError | null | undefined)?.response?.data
  if (!data || typeof data !== 'object') return fallback
  const body = data as { detail?: unknown; error?: { message?: unknown } }
  if (typeof body.detail === 'string' && body.detail.trim()) return body.detail
  if (Array.isArray(body.detail)) {
    const messages = body.detail.flatMap((entry) =>
      entry && typeof entry.msg === 'string' ? [entry.msg] : [],
    )
    if (messages.length) return messages.join('\n')
  }
  if (typeof body.error?.message === 'string' && body.error.message.trim()) {
    return body.error.message
  }
  return fallback
}

export const decodeApiError = async (error: unknown): Promise<void> => {
  const response = (error as ApiError | null | undefined)?.response
  // Downloads request blobs even when the API returns a JSON error response.
  if (response?.data instanceof Blob) {
    try {
      response.data = JSON.parse(await response.data.text())
    } catch {
      // Keep the original response when it is not JSON.
    }
  }
}
