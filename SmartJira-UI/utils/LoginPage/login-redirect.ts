export const getLoginRedirect = (value: unknown): string => {
  if (typeof value !== 'string' || !value.startsWith('/')) return '/home-page'
  try {
    const url = new URL(value, 'https://app.local')
    if (
      url.origin !== 'https://app.local' ||
      ['/', '/login', '/register'].includes(
        url.pathname.replace(/\/$/, '') || '/',
      )
    ) {
      return '/home-page'
    }
    return `${url.pathname}${url.search}${url.hash}`
  } catch {
    return '/home-page'
  }
}
