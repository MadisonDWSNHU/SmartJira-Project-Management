<script setup lang="ts">
defineProps<{
  loading?: boolean
  loadingLabel: string
}>()
</script>

<template>
  <v-data-table class="uni-data-table" theme="dark" :loading="loading">
    <template v-for="(_, name) in $slots" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps" />
    </template>

    <template #loader="{ color, isActive }">
      <v-progress-linear
        :active="isActive"
        :color="color"
        :aria-label="loadingLabel"
        height="2"
        indeterminate
      />
    </template>

    <template #bottom>
      <div class="uni-data-table-footer">
        <v-data-table-footer />
      </div>
    </template>
  </v-data-table>
</template>

<style scoped>
.uni-data-table {
  --v-table-header-height: var(--data-table-header-height, 64px);
  --v-table-row-height: var(--data-table-row-height, 85px);
  background: transparent;
  border-radius: 10px;
  color: #eef7ff;
  overflow: hidden;
}

.uni-data-table :deep(table) {
  min-width: var(--data-table-min-width, 820px);
}

.uni-data-table :deep(.v-data-table__th) {
  font-weight: 700;
  font-size: 1.05rem;
  color: #eef7ff;
  border-bottom-color: rgba(75, 139, 184, 0.32);
  background: linear-gradient(
    90deg,
    rgba(27, 79, 117, 0.95),
    rgba(16, 54, 84, 0.95)
  );
  border-right: 1px solid rgba(111, 177, 226, 0.18);
  white-space: nowrap;
  padding: 8px 12px !important;
}

.uni-data-table :deep(.v-data-table-header__content) {
  font-weight: 800;
  color: #eef7ff;
  font-size: 14px;
}

.uni-data-table :deep(.v-data-table__thead) {
  box-shadow: inset 0 -1px 0 rgba(75, 139, 184, 0.35);
}

.uni-data-table :deep(td) {
  background: rgba(7, 32, 54, 0.4);
  color: #e1edf7;
  font-size: 0.875rem;
  border-bottom-color: rgba(111, 177, 226, 0.18);
  padding: 6px 12px !important;
  line-height: 1.3;
}

.uni-data-table :deep(.v-data-table__tr:last-child td) {
  border-bottom: none;
}

.uni-data-table :deep(.v-data-table__tbody tr:nth-child(even) td) {
  background: rgba(22, 64, 97, 0.24);
}

.uni-data-table :deep(.v-data-table__tbody tr:hover td) {
  background: rgba(45, 108, 154, 0.25);
}

.uni-data-table-footer {
  background: rgba(7, 30, 51, 0.65);
  color: #c4d9ea;
  padding: var(--data-table-footer-padding, 4px 10px);
  border-top: 1px solid rgba(75, 139, 184, 0.32);
  border-bottom-left-radius: 10px;
  border-bottom-right-radius: 10px;
}

.uni-data-table-footer :deep(.v-data-table-footer__items-per-page),
.uni-data-table-footer :deep(.v-data-table-footer__info),
.uni-data-table-footer :deep(.v-field__input),
.uni-data-table-footer :deep(.v-icon) {
  color: #c4d9ea;
}
</style>
