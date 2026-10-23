<script setup lang="ts">
withDefaults(defineProps<{ label: string; class?: string; dot?: boolean }>(), { dot: false })
</script>

<template>
  <span :class="['inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ring-inset', $props.class || 'bg-slate-500/15 text-slate-700 ring-slate-500/30']">
    <span v-if="dot" class="h-1.5 w-1.5 rounded-full bg-current" />
    {{ label }}
  </span>
</template>
