<script setup lang="ts">
import UniSearchField from '~/components/Universal/Uni-SearchBar.vue'

const search = defineModel<string>({ required: true })
</script>

<template>
  <UniSearchField v-model="search" label="Search key or task" />
</template>