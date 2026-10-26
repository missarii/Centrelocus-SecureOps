<script setup lang="ts">
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ title: string; message?: string; icon?: string }>(), { icon: 'search' })
</script>

<template>
  <div class="flex flex-col items-center justify-center px-6 py-14 text-center">
    <div class="mb-3 rounded-full border border-ink-600 bg-ink-800 p-3 text-slate-600">
      <AppIcon :name="icon" :size="22" />
    </div>
    <p class="text-sm font-medium text-slate-800">{{ title }}</p>
    <p v-if="message" class="mt-1 max-w-sm text-sm text-slate-500">{{ message }}</p>
    <div class="mt-4"><slot /></div>
  </div>
</template>
