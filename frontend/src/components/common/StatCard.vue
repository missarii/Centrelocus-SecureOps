<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(
  defineProps<{ label: string; value: string | number; hint?: string; icon?: string; tone?: string; loading?: boolean }>(),
  { tone: 'text-brand-700 bg-brand-500/10', icon: 'activity', loading: false },
)
</script>

<template>
  <div class="panel panel-hover group p-4">
    <div class="pointer-events-none absolute -right-8 -top-8 h-20 w-20 rounded-full bg-brand-500/10 blur-xl transition-all duration-500 group-hover:bg-brand-500/20" aria-hidden="true" />
    <div class="relative flex items-start justify-between gap-3">
      <p class="text-xs font-semibold uppercase tracking-wide text-slate-500">{{ label }}</p>
      <span :class="['rounded-lg p-1.5 shadow-sm transition-transform duration-300 group-hover:scale-110', tone]"><AppIcon :name="icon" :size="15" /></span>
    </div>
    <div v-if="loading" class="skeleton relative mt-3 h-7 w-20" />
    <p v-else class="relative mt-2 text-2xl font-bold tracking-tight text-slate-900 transition-colors duration-300 group-hover:text-brand-700">{{ value }}</p>
    <p v-if="hint" class="relative mt-1 text-xs text-slate-500">{{ hint }}</p>
  </div>
</template>
