<script setup lang="ts">
import { h } from 'vue'
import { VTooltip } from 'vuetify/components'

const props = withDefaults(
  defineProps<{
    text?: string
    heading?: string
    lines?: string[]
    location?: 'top' | 'bottom' | 'left' | 'right'
    disabled?: boolean
    contentOnly?: boolean
  }>(),
  {
    text: '',
    heading: '',
    location: 'top',
    disabled: false,
    contentOnly: false,
  },
)

// Both modes render the same content; charts control their own visibility and position.
const TooltipBody = () =>
  h('div', { class: 'app-tooltip-content' }, [
    props.heading
      ? h('p', { class: 'app-tooltip-heading' }, props.heading)
      : null,
    ...(props.lines ?? [props.text]).map((line, index) =>
      h('p', { key: index }, line),
    ),
  ])
</script>

<template>
  <TooltipBody v-if="contentOnly" />
  <VTooltip
    v-else
    :location="location"
    :disabled="disabled"
    location-strategy="connected"
    scroll-strategy="close"
    :viewport-margin="24"
    max-width="min(360px, calc(100vw - 48px))"
    :offset="8"
    :open-delay="150"
    content-class="app-tooltip-overlay"
  >
    <template #activator="{ props: activatorProps }">
      <slot name="activator" :props="activatorProps" />
    </template>
    <TooltipBody />
  </VTooltip>
</template>

<style>
.app-tooltip-content {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
  max-width: min(360px, calc(100vw - 48px));
  max-height: min(480px, calc(100dvh - 48px));
  overflow-y: auto;
  padding: 12px 14px;
  border: 1px solid #365b78;
  border-radius: 8px;
  background: #0c1f33;
  color: #eef7ff;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3);
  font-family: Arial, Helvetica, sans-serif;
  font-size: 15px;
  font-weight: 400;
  line-height: 1.5;
  letter-spacing: normal;
  text-align: left;
  text-transform: none;
  overflow-wrap: anywhere;
  white-space: pre-line;
}

.app-tooltip-content p {
  margin: 0;
  font: inherit;
  color: inherit;
}

.app-tooltip-content p + p {
  margin-top: 4px;
}

.app-tooltip-content .app-tooltip-heading {
  font-weight: 600;
}

.v-tooltip > .v-overlay__content.app-tooltip-overlay {
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #eef7ff;
  box-shadow: none;
  opacity: 1;
}
</style>
