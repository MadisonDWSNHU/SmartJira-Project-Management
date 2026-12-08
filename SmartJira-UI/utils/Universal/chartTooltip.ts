import { h, render } from 'vue'
import type { Chart, ChartType, Plugin, TooltipModel } from 'chart.js'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'

type TooltipState = {
  element: HTMLDivElement
  hide: () => void
}
const tooltips = new WeakMap<Chart, TooltipState>()

/** Render chart callbacks with the exact same component used by UI tooltips. */
export function externalChartTooltip({
  chart,
  tooltip,
}: {
  chart: Chart
  tooltip: TooltipModel<ChartType>
}) {
  if (typeof document === 'undefined') return
  let state = tooltips.get(chart)
  // Filtering out a comparison series can leave an active tooltip with no observations.
  if (!tooltip.opacity || !tooltip.dataPoints?.length) {
    if (state) state.hide()
    return
  }
  if (!state) {
    const element = document.createElement('div')
    element.setAttribute('role', 'tooltip')
    Object.assign(element.style, {
      position: 'fixed',
      zIndex: '10000',
      pointerEvents: 'none',
    })
    document.body.appendChild(element)
    const hide = () => {
      element.style.display = 'none'
    }
    state = { element, hide }
    tooltips.set(chart, state)
    window.addEventListener('scroll', hide, true)
    window.addEventListener('resize', hide)
    window.addEventListener('blur', hide)
  }
  const lines = [
    ...(tooltip.beforeBody ?? []),
    ...(tooltip.body ?? []).flatMap((body) => [
      ...body.before,
      ...body.lines,
      ...body.after,
    ]),
    ...(tooltip.afterBody ?? []),
    ...(tooltip.footer ?? []),
  ]
  render(
    h(UniTooltip, {
      contentOnly: true,
      heading: (tooltip.title ?? []).join('\n'),
      lines,
    }),
    state.element,
  )
  const margin = 24
  const viewport = window.visualViewport
  const viewportLeft = viewport?.offsetLeft ?? 0
  const viewportTop = viewport?.offsetTop ?? 0
  const viewportWidth = viewport?.width ?? document.documentElement.clientWidth
  const viewportHeight =
    viewport?.height ?? document.documentElement.clientHeight
  const minLeft = viewportLeft + margin
  const minTop = viewportTop + margin
  const right = viewportLeft + viewportWidth - margin
  const bottom = viewportTop + viewportHeight - margin
  // Measure at a stable width rather than the space left at the previous hover position.
  state.element.style.visibility = 'hidden'
  state.element.style.width = 'max-content'
  state.element.style.maxWidth = `${Math.max(0, Math.min(360, viewportWidth - margin * 2))}px`
  state.element.style.left = `${minLeft}px`
  state.element.style.top = `${minTop}px`
  state.element.style.display = 'block'
  const canvas = chart.canvas.getBoundingClientRect()
  const rect = state.element.getBoundingClientRect()
  const anchorX = canvas.left + (tooltip.caretX * canvas.width) / chart.width
  const anchorY = canvas.top + (tooltip.caretY * canvas.height) / chart.height
  const preferredLeft =
    anchorX + 16 + rect.width <= right
      ? anchorX + 16
      : anchorX - rect.width - 16
  const preferredTop =
    anchorY + 16 + rect.height <= bottom
      ? anchorY + 16
      : anchorY - rect.height - 16
  const left = Math.max(minLeft, Math.min(preferredLeft, right - rect.width))
  const top = Math.max(minTop, Math.min(preferredTop, bottom - rect.height))
  state.element.style.left = `${left}px`
  state.element.style.top = `${top}px`
  state.element.style.visibility = 'visible'
}

export const chartTooltipCleanup: Plugin = {
  id: 'sharedTooltipCleanup',
  afterDestroy(chart) {
    const state = tooltips.get(chart)
    if (!state) return
    window.removeEventListener('scroll', state.hide, true)
    window.removeEventListener('resize', state.hide)
    window.removeEventListener('blur', state.hide)
    render(null, state.element)
    state.element.remove()
    tooltips.delete(chart)
  },
}
