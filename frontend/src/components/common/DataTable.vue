<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import EmptyState from './EmptyState.vue'
import ErrorState from './ErrorState.vue'

export interface Column {
  key: string
  label: string
  sortable?: boolean
  align?: 'left' | 'right' | 'center'
  class?: string
}

const props = withDefaults(
  defineProps<{
    columns: Column[]
    rows: Record<string, unknown>[]
    loading?: boolean
    error?: string
    emptyTitle?: string
    emptyMessage?: string
    rowKey?: string
    clickable?: boolean
    sort?: string
  }>(),
  { loading: false, emptyTitle: 'No records found', emptyMessage: 'Try changing the filters.', rowKey: 'id', clickable: false },
)
const emit = defineEmits<{ 'row-click': [row: Record<string, unknown>]; sort: [key: string]; retry: [] }>()
</script>

<template>
  <div class="panel overflow-hidden">
    <ErrorState v-if="props.error" :message="props.error" @retry="emit('retry')" />
    <div v-else class="overflow-x-auto">
      <table class="min-w-full divide-y divide-ink-700/70">
        <thead class="bg-ink-800/60">
          <tr>
            <th v-for="column in props.columns" :key="column.key" scope="col" class="table-head" :class="[column.class]">
              <button
                v-if="column.sortable"
                class="inline-flex items-center gap-1 hover:text-slate-800"
                @click="emit('sort', column.key)"
              >
                {{ column.label }}
                <span class="text-[9px]" :class="props.sort?.replace('-', '') === column.key ? 'text-brand-700' : 'text-slate-500'">▲</span>
              </button>
              <template v-else>{{ column.label }}</template>
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-ink-800">
          <template v-if="props.loading">
            <tr v-for="index in 6" :key="`skeleton-${index}`">
              <td v-for="column in props.columns" :key="column.key" class="px-4 py-3">
                <div class="skeleton h-4" :style="{ width: `${55 + ((index * 7 + column.key.length * 3) % 40)}%` }" />
              </td>
            </tr>
          </template>
          <template v-else-if="props.rows.length === 0">
            <tr>
              <td :colspan="props.columns.length">
                <EmptyState :title="props.emptyTitle" :message="props.emptyMessage" icon="list" />
              </td>
            </tr>
          </template>
          <tr
            v-for="row in props.rows"
            v-else
            :key="String(row[props.rowKey])"
            :class="['transition-colors hover:bg-ink-800/60', props.clickable ? 'cursor-pointer' : '']"
            @click="props.clickable && emit('row-click', row)"
          >
            <td v-for="column in props.columns" :key="column.key" class="table-cell" :class="[column.class]">
              <slot :name="`cell-${column.key}`" :row="row" :value="row[column.key]">
                {{ row[column.key] ?? '—' }}
              </slot>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <slot name="footer" />
  </div>
</template>
