<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string | number | null | undefined
    label?: string
    error?: string
    hint?: string
    type?: string
    placeholder?: string
    required?: boolean
    disabled?: boolean
    autocomplete?: string
    min?: string | number
    max?: string | number
    step?: string | number
  }>(),
  { type: 'text', required: false, disabled: false },
)
const emit = defineEmits<{ 'update:modelValue': [value: string]; blur: [] }>()
const id = useId()
const value = computed({
  get: () => (props.modelValue === null || props.modelValue === undefined ? '' : String(props.modelValue)),
  set: (next: string) => emit('update:modelValue', next),
})
</script>

<template>
  <div>
    <label v-if="props.label" :for="id" class="field-label">
      {{ props.label }} <span v-if="props.required" class="text-red-400">*</span>
    </label>
    <input
      :id="id"
      v-model="value"
      :type="props.type"
      :placeholder="props.placeholder"
      :disabled="props.disabled"
      :autocomplete="props.autocomplete"
      :min="props.min"
      :max="props.max"
      :step="props.step"
      :aria-invalid="Boolean(props.error)"
      :class="['field', props.error ? 'border-red-500/70 focus:border-red-400 focus:ring-red-400/50' : '']"
      @blur="emit('blur')"
    />
    <p v-if="props.error" class="mt-1 text-xs text-red-700">{{ props.error }}</p>
    <p v-else-if="props.hint" class="mt-1 text-xs text-slate-500">{{ props.hint }}</p>
  </div>
</template>
