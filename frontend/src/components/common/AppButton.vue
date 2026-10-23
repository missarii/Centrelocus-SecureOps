<script setup lang="ts">
import { computed } from 'vue'
import AppIcon from './AppIcon.vue'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
    size?: 'sm' | 'md'
    type?: 'button' | 'submit'
    loading?: boolean
    disabled?: boolean
    icon?: string
    block?: boolean
  }>(),
  { variant: 'primary', size: 'md', type: 'button', loading: false, disabled: false, block: false },
)

const classes = computed(() => {
  const base =
    'group inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition-all duration-300 hover:-translate-y-px active:translate-y-0 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0 focus-visible:ring-2 focus-visible:ring-brand-400/70'
  const sizes = props.size === 'sm' ? 'px-2.5 py-1.5 text-xs' : 'px-4 py-2 text-sm'
  const variants = {
    primary: 'bg-brand-gradient text-white shadow-glow hover:shadow-lift hover:brightness-110',
    secondary: 'border border-brand-200 bg-white/80 text-slate-800 shadow-sm backdrop-blur hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 hover:shadow-panel',
    ghost: 'text-slate-600 hover:bg-brand-50 hover:text-brand-700',
    danger: 'bg-gradient-to-r from-rose-600 to-red-500 text-white shadow-glow hover:brightness-110',
  }
  return [base, sizes, variants[props.variant], props.block ? 'w-full' : ''].join(' ')
})
</script>

<template>
  <button :type="props.type" :class="classes" :disabled="props.disabled || props.loading">
    <span v-if="props.loading" class="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
    <AppIcon v-else-if="props.icon" :name="props.icon" :size="props.size === 'sm' ? 14 : 16" />
    <slot />
  </button>
</template>
