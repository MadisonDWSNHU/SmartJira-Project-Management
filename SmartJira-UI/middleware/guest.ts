import { useAuthStore } from '~/stores/auth'

export default defineNuxtRouteMiddleware(() => {
  if (import.meta.server) return
  // Visiting a sign-in page explicitly starts a fresh login.
  useAuthStore().clearSession()
})
