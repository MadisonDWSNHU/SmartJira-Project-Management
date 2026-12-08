import { useAuthStore } from '~/stores/auth'

export default defineNuxtRouteMiddleware(async (to) => {
  const loginRoute = {
    path: '/login',
    query: { returnUrl: to.fullPath },
  }
  // Await session validation before the protected page can render.
  if (import.meta.server) return

  const auth = useAuthStore()

  if (!auth.isAuthenticated) {
    await auth.restore()
  }

  if (!auth.isAuthenticated) {
    return navigateTo(loginRoute, { replace: true })
  }

  await auth.refreshAdminStatus()
})
