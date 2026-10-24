<script setup lang="ts">
import AppIcon from './AppIcon.vue'
import { formatNumber } from '@/utils/format'

withDefaults(defineProps<{ page: number; pages: number; total: number; perPage?: number }>(), { perPage: 20 })
const emit = defineEmits<{ 'update:page': [page: number] }>()

function go(page: number) {
  emit('update:page', page)
}
</script>

<template>
  <div class="flex flex-col items-center justify-between gap-3 border-t border-ink-700/70 px-4 py-3 sm:flex-row">
    <p class="text-xs text-slate-500">
      Page {{ page }} of {{ Math.max(pages, 1) }} · {{ formatNumber(total) }} records
    </p>
    <div class="flex items-center gap-1">
      <button
        class="rounded-md border border-ink-600 p-1.5 text-slate-700 disabled:opacity-40"
        :disabled="page <= 1"
        aria-label="Previous page"
        @click="go(page - 1)"
      >
        <AppIcon name="chevron-left" :size="15" />
      </button>
      <button
        v-for="candidate in [page - 1, page, page + 1].filter((value) => value >= 1 && value <= Math.max(pages, 1))"
        :key="candidate"
        :class="[
          'min-w-[30px] rounded-md px-2 py-1.5 text-xs',
          candidate === page ? 'bg-brand-500 text-ink-950' : 'border border-ink-600 text-slate-700 hover:bg-ink-700',
        ]"
        @click="go(candidate)"
      >
        {{ candidate }}
      </button>
      <button
        class="rounded-md border border-ink-600 p-1.5 text-slate-700 disabled:opacity-40"
        :disabled="page >= pages"
        aria-label="Next page"
        @click="go(page + 1)"
      >
        <AppIcon name="chevron-right" :size="15" />
      </button>
    </div>
  </div>
</template>
