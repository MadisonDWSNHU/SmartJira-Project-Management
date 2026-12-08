type ScrollAnimation = {
  destination: number
  position: number
  time: number
  direction: number
}
const animations = new WeakMap<HTMLElement, ScrollAnimation>()

function scrollPage(target: HTMLElement, delta: number) {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    target.scrollBy({ top: delta, behavior: 'instant' })
    return
  }
  const maximum = Math.max(0, target.scrollHeight - target.clientHeight)
  const clamp = (value: number) => Math.max(0, Math.min(maximum, value))
  const active = animations.get(target)
  if (active) {
    // Accumulate wheel input without restarting the animation; reverse immediately.
    active.destination = clamp(
      (Math.sign(delta) === active.direction
        ? active.destination
        : target.scrollTop) + delta,
    )
    active.direction = Math.sign(delta)
    return
  }
  const animation: ScrollAnimation = {
    destination: clamp(target.scrollTop + delta),
    position: target.scrollTop,
    time: performance.now(),
    direction: Math.sign(delta),
  }
  animations.set(target, animation)
  const step = (time: number) => {
    // Yield if a scrollbar, keyboard gesture, or native page scroll takes over.
    if (
      !target.isConnected ||
      Math.abs(target.scrollTop - animation.position) > 2
    ) {
      animations.delete(target)
      return
    }
    const distance = animation.destination - target.scrollTop
    const elapsed = Math.max(1, time - animation.time)
    const next =
      Math.abs(distance) < 1
        ? animation.destination
        : target.scrollTop + distance * (1 - Math.exp(-elapsed / 45))
    target.scrollTo({ top: next, behavior: 'instant' })
    animation.position = target.scrollTop
    animation.time = time
    if (Math.abs(animation.destination - target.scrollTop) > 1)
      requestAnimationFrame(step)
    else {
      target.scrollTo({ top: animation.destination, behavior: 'instant' })
      animations.delete(target)
    }
  }
  requestAnimationFrame(step)
}

/** Keep wheel gestures on the page unless a list uses overlay scrollbars or its gutter is targeted. */
export function scrollPageOutsideScrollbar(event: WheelEvent) {
  if (event.ctrlKey || !event.deltaY) return
  const list = event.currentTarget as HTMLElement
  const bounds = list.getBoundingClientRect()
  const style = getComputedStyle(list)
  const rightBorder = parseFloat(style.borderRightWidth) || 0
  const scrollbarWidth =
    list.offsetWidth - list.clientWidth - list.clientLeft - rightBorder
  const scrollbarLeft = bounds.left + list.clientLeft + list.clientWidth
  if (
    list.scrollHeight > list.clientHeight &&
    (scrollbarWidth <= 0 ||
      (event.clientX >= scrollbarLeft &&
        event.clientX < bounds.right - rightBorder))
  )
    return

  const page = document.scrollingElement as HTMLElement | null
  let target = list.parentElement
  const scrollable = (element: HTMLElement) =>
    element.scrollHeight > element.clientHeight &&
    (event.deltaY < 0
      ? element.scrollTop > 0
      : element.scrollTop + element.clientHeight < element.scrollHeight)
  while (target && target !== page) {
    if (
      /(auto|scroll)/.test(getComputedStyle(target).overflowY) &&
      scrollable(target)
    )
      break
    target = target.parentElement
  }
  target = target ?? page
  if (!target) return
  event.preventDefault()
  const unit =
    event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? target.clientHeight : 1
  scrollPage(target, event.deltaY * unit)
}
