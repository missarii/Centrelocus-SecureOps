<script setup lang="ts">
import { computed, useId } from 'vue'

interface Option {
  value: string
  label: string
}

const props = withDefaults(
  defineProps<{
    modelValue: string | null | undefined
    options: Option[]
    label?: string
    error?: string
    placeholder?: string
    required?: boolean
    disabled?: boolean
    includePlaceholder?: boolean
  }>(),
  { includePlaceholder: true, required: false, disabled: false },
)
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
const id = useId()
const value = computed({
  get: () => props.modelValue ?? '',
  set: (next: string) => emit('update:modelValue', next),
})
</script>

<template>
  <div>
    <label v-if="props.label" :for="id" class="field-label">
      {{ props.label }} <span v-if="props.required" class="text-red-400">*</span>
    </label>
    <select :id="id" v-model="value" :disabled="props.disabled" :class="['field', props.error ? 'border-red-500/70' : '']">
      <option v-if="props.includePlaceholder" value="">{{ props.placeholder || 'Select…' }}</option>
      <option v-for="option in props.options" :key="option.value" :value="option.value">{{ option.label }}</option>
    </select>
    <p v-if="props.error" class="mt-1 text-xs text-red-700">{{ props.error }}</p>
  </div>
</template>
