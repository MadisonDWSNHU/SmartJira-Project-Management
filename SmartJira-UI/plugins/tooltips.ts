import { Chart as ChartJS, Tooltip } from 'chart.js'
import {
  chartTooltipCleanup,
  externalChartTooltip,
} from '~/utils/Universal/chartTooltip'

export default defineNuxtPlugin(() => {
  ChartJS.register(Tooltip, chartTooltipCleanup)
  ChartJS.defaults.plugins.tooltip.enabled = false
  ChartJS.defaults.plugins.tooltip.external = externalChartTooltip
})
