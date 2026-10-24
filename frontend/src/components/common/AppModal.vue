<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import AppIcon from './AppIcon.vue'

const props = withDefaults(
  defineProps<{ open: boolean; title: string; description?: string; size?: 'sm' | 'md' | 'lg' }>(),
  { size: 'md' },
)
const emit = defineEmits<{ close: [] }>()

function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open) emit('close')
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      document.addEventListener('keydown', onKey)
      document.body.style.overflow = 'hidden'
    } else {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  },
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition duration-150" enter-from-class="opacity-0" leave-active-class="transition duration-100" leave-to-class="opacity-0"
    >
      <div v-if="props.open" class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/70 p-4 pt-[8vh]" @click.self="emit('close')">
        <div
          role="dialog"
          aria-modal="true"
          :aria-label="props.title"
          :class="[
            'panel w-full bg-ink-850 p-5 shadow-2xl',
            props.size === 'sm' ? 'max-w-md' : props.size === 'lg' ? 'max-w-3xl' : 'max-w-xl',
          ]"
        >
          <div class="mb-4 flex items-start justify-between gap-4">
            <div>
              <h2 class="text-lg font-semibold text-slate-900">{{ props.title }}</h2>
              <p v-if="props.description" class="mt-1 text-sm text-slate-600">{{ props.description }}</p>
            </div>
            <button class="rounded-md p-1 text-slate-600 hover:bg-ink-700 hover:text-slate-900" aria-label="Close dialog" @click="emit('close')">
              <AppIcon name="close" />
            </button>
          </div>
          <slot />
        </div>
      </div>
    </Transition>
  </Teleport>
</template>
