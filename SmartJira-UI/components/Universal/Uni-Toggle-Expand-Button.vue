<script setup lang="ts">
const props = defineProps<{
  collapsed?: boolean
}>()

const emit = defineEmits<{
  (event: 'click'): void
}>()
</script>

<template>
  <v-btn
    icon
    variant="text"
    size="20"
    class="toggle"
    :aria-label="props.collapsed ? 'Expand task' : 'Collapse task'"
    @click.stop="emit('click')"
  >
    <v-icon
      :icon="props.collapsed ? 'mdi-plus' : 'mdi-minus'"
      size="16"
      class="toggle-icon"
    />
  </v-btn>
</template>

<style scoped>
.toggle {
  min-width: 22px;
  width: 22px;
  height: 22px;
  color: #1f5f92;
  border: 1px solid #9dccf4;
  background: rgba(116, 181, 229, 0.18);
  border-radius: 5px;
  padding: 0;
}

.toggle:hover {
  background: rgba(116, 181, 229, 0.28);
  border-color: #cfe8fb;
}

.toggle-icon {
  color: #1f5f92;
}
</style>
