<template>
  <v-card flat class="table-panel" theme="dark">
    <slot />
  </v-card>
</template>

<style scoped>
.table-panel {
  background: linear-gradient(
    145deg,
    rgba(16, 61, 96, 0.92),
    rgba(6, 30, 51, 0.98)
  );
  border-radius: 14px;
  border: 1px solid rgba(111, 177, 226, 0.22);
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
  color: #eef7ff;
  padding: 0.8rem 0.8rem 0.6rem;
  overflow: hidden;
}
</style>
