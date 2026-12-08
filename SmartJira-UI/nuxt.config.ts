// https://nuxt.com/docs/api/configuration/nuxt-config
export default defineNuxtConfig({
  // Hash routes and localStorage authentication are resolved in the browser.
  ssr: false,
  router: {
    options: {
      hashMode: true,
    },
  },
  srcDir: '.',
  dir: {
    app: 'app',
  },
  app: {
    head: {
      link: [
        { rel: 'icon', href: '/favicon.ico', sizes: 'any' },
        { rel: 'icon', type: 'image/png', sizes: '32x32', href: '/favicon-32x32.png' },
        { rel: 'icon', type: 'image/png', sizes: '16x16', href: '/favicon-16x16.png' },
        { rel: 'apple-touch-icon', sizes: '180x180', href: '/apple-touch-icon.png' },
      ],
    },
  },
  imports: {
    dirs: ['utils/**'],
  },
  runtimeConfig: {
    public: {
      apiBase: process.env.NUXT_PUBLIC_API_BASE || 'http://localhost:8000',
    },
  },
  compatibilityDate: '2025-07-15',
  devtools: { enabled: true },
  build: {
    transpile: ['vuetify'],
  },
})
