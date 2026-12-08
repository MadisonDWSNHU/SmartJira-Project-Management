import authMiddleware from './auth'

export default defineNuxtRouteMiddleware((to, from) => {
  if (to.path === '/') return navigateTo('/home-page', { replace: true })
  // These pages use the guest guard; all other pages require authentication.
  if (['/login', '/register'].includes(to.path.replace(/\/$/, ''))) return
  return authMiddleware(to, from)
})
