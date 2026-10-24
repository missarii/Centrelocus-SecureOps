<script setup lang="ts">
import { useUiStore } from '@/stores/ui'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()
const icons: Record<string, string> = { success: 'check', error: 'alert-circle', info: 'info' }
const tones: Record<string, string> = {
  success: 'border-emerald-500/40 bg-emerald-50 text-emerald-800',
  error: 'border-red-500/40 bg-red-500/10 text-red-700',
  info: 'border-sky-500/40 bg-sky-50 text-sky-800',
}
</script>

<template>
  <div class="pointer-events-none fixed right-4 top-4 z-[100] flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2">
    <TransitionGroup
      enter-active-class="transition duration-300 ease-out" enter-from-class="translate-x-6 opacity-0 scale-95" enter-to-class="translate-x-0 opacity-100 scale-100"
      leave-active-class="transition duration-200" leave-from-class="opacity-100" leave-to-class="translate-x-4 opacity-0 scale-95"
      move-class="transition duration-300"
    >
      <div
        v-for="toast in ui.toasts"
        :key="toast.id"
        :class="['pointer-events-auto flex items-start gap-2.5 rounded-xl border px-3 py-2.5 text-sm shadow-lift backdrop-blur-md', tones[toast.kind]]"
        role="status"
      >
        <AppIcon :name="icons[toast.kind]" :size="16" class="mt-0.5" />
        <p class="flex-1">{{ toast.message }}</p>
        <button aria-label="Dismiss" class="text-current/70 hover:text-current" @click="ui.dismiss(toast.id)">
          <AppIcon name="close" :size="14" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
