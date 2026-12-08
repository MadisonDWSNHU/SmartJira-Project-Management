import { useAuthStore } from '~/stores/auth'

export default defineNuxtRouteMiddleware(async (to) => {
  // Auth is restored from localStorage, so avoid SSR redirects.
  if (import.meta.server) return

  const auth = useAuthStore()

  if (!auth.isAuthenticated) {
    await auth.restore()
  }

  if (!auth.isAuthenticated) {
    return navigateTo(
      { path: '/login', query: { returnUrl: to.fullPath } },
      { replace: true },
    )
  }

  if (!auth.isAdmin) {
    await auth.refreshAdminStatus()
  }

  if (!auth.isAdmin) {
    return navigateTo('/home-page')
  }
})
