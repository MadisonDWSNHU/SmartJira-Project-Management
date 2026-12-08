import 'vuetify/styles'
import '@mdi/font/css/materialdesignicons.css'

import { createVuetify } from 'vuetify'
import * as components from 'vuetify/components'
import * as directives from 'vuetify/directives'
import { SmartColors, SmartBtnBackground } from '~/utils/Universal/colors'

export default defineNuxtPlugin((nuxtApp) => {
  // Root variables also work outside Vuetify components and in teleported dialogs.
  const colorVariables = Object.entries(SmartColors)
    .map(([name, value]) => {
      const cssName = name.replace(/([a-z])([A-Z])/g, '$1-$2').toLowerCase()
      return `--${cssName}: ${value};`
    })
    .join('\n')

  useHead({
    style: [
      {
        key: 'smart-colors',
        textContent: `:root {\n${colorVariables}\n--smart-btn-background: ${SmartBtnBackground};\n}`,
      },
    ],
  })

  const vuetify = createVuetify({
    ssr: true,
    components,
    directives,
    theme: {
      themes: {
        light: { colors: { ...SmartColors } },
        dark: { colors: { ...SmartColors } },
      },
    },
  })

  nuxtApp.vueApp.use(vuetify)
})
