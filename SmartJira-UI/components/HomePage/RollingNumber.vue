<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    value: number
    suffix?: string
    signed?: boolean
    absolute?: boolean
  }>(),
  {
    suffix: '',
    signed: false,
    absolute: false,
  },
)

const mounted = ref(false)
const direction = ref('digit-up')

const displayedValue = computed(() =>
  props.absolute ? Math.abs(props.value) : props.value,
)

const numberText = computed(() => Math.abs(displayedValue.value).toFixed(2))

const sign = computed(() => {
  if (displayedValue.value < 0) return '-'
  if (props.signed && displayedValue.value > 0) return '+'
  return ''
})

// Identify digits by decimal position, so adding a leading
// digit doesn't shift the identity of the existing digits.
const characters = computed(() => {
  const decimalIndex = numberText.value.indexOf('.')

  return [...numberText.value].map((character, index) => ({
    character,
    digit: /^\d$/.test(character),
    position: index - decimalIndex,
  }))
})

watch(
  () => props.value,
  (next, previous) => {
    direction.value = next >= previous ? 'digit-up' : 'digit-down'
  },
  { flush: 'sync' },
)

onMounted(() => {
  mounted.value = true
})
</script>

<template>
  <span
    class="rolling-number"
    role="img"
    :aria-label="`${sign}${numberText}${suffix}`"
  >
    <span aria-hidden="true" class="number-content">
      <span v-if="sign">{{ sign }}</span>

      <template v-for="item in characters" :key="item.position">
        <span v-if="item.digit" class="digit-window">
          <Transition :name="direction">
            <span v-if="mounted" :key="item.character" class="digit">
              {{ item.character }}
            </span>
          </Transition>
        </span>

        <span v-else>{{ item.character }}</span>
      </template>

      <span v-if="suffix">{{ suffix }}</span>
    </span>
  </span>
</template>

<style scoped>
.rolling-number {
  display: inline-block;
  vertical-align: bottom;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.number-content {
  display: inline-flex;
  align-items: baseline;
}

.digit-window {
  display: inline-grid;
  width: 1ch;
  height: 1em;
  overflow: hidden;
}

.digit {
  grid-area: 1 / 1;
  display: block;
  text-align: center;
}

.digit-up-enter-active,
.digit-up-leave-active,
.digit-down-enter-active,
.digit-down-leave-active {
  transition: transform 500ms cubic-bezier(0.22, 1, 0.36, 1);
}

.digit-up-enter-from {
  transform: translateY(100%);
}

.digit-up-leave-to {
  transform: translateY(-100%);
}

.digit-down-enter-from {
  transform: translateY(-100%);
}

.digit-down-leave-to {
  transform: translateY(100%);
}

@media (prefers-reduced-motion: reduce) {
  .digit {
    transition: none;
  }
}
</style>
