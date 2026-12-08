import axios, { type InternalAxiosRequestConfig } from 'axios'
import { useAuthStore } from '~/stores/auth'
import { decodeApiError } from '@/utils/Universal/api-errors'

export const useAPI = () => {
  const config = useRuntimeConfig()
  const auth = useAuthStore()

  const api = axios.create({
    baseURL: config.public.apiBase,
  })

  const publicPaths = new Set([
    '/users/login',
    '/users/refresh',
    '/users/request-password-reset',
    '/users/reset-password',
  ])
  const isPublic = (request: InternalAxiosRequestConfig) =>
    publicPaths.has(request.url ?? '') ||
    (request.url === '/users' && request.method === 'post')

  api.interceptors.request.use((request) => {
    if (!isPublic(request) && auth.accessToken) {
      request.headers.set('Authorization', `Bearer ${auth.accessToken}`)
    }
    return request
  })
  api.interceptors.response.use(
    (response) => response,
    async (error) => {
      await decodeApiError(error)
      const request = error.config as
        (InternalAxiosRequestConfig & { _authRetried?: boolean }) | undefined
      if (error.response?.status === 401 && request && !isPublic(request)) {
        if (request._authRetried) {
          auth.logout()
        } else if (auth.accessToken || auth.refreshToken) {
          request._authRetried = true
          // A concurrent request may already have rotated the token pair.
          const sentToken = request.headers.get('Authorization')
          if (auth.accessToken && sentToken !== `Bearer ${auth.accessToken}`) {
            return api.request(request)
          }
          await auth.refreshSession()
          return api.request(request)
        }
      }

      return Promise.reject(error)
    },
  )

  return api
}
