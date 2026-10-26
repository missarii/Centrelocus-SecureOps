<script setup lang="ts">
import AppButton from './AppButton.vue'
import AppIcon from './AppIcon.vue'

withDefaults(defineProps<{ message: string; title?: string }>(), { title: 'Could not load this data' })
const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <div class="flex flex-col items-center justify-center px-6 py-12 text-center">
    <div class="mb-3 rounded-full border border-red-500/30 bg-red-500/10 p-3 text-red-700">
      <AppIcon name="alert-circle" :size="22" />
    </div>
    <p class="text-sm font-medium text-slate-800">{{ title }}</p>
    <p class="mt-1 max-w-md text-sm text-slate-500">{{ message }}</p>
    <AppButton class="mt-4" variant="secondary" icon="refresh" @click="emit('retry')">Try again</AppButton>
  </div>
</template>
