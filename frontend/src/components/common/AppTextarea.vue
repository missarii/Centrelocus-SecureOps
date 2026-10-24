<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string | null | undefined
    label?: string
    error?: string
    hint?: string
    rows?: number
    placeholder?: string
    required?: boolean
    maxlength?: number
  }>(),
  { rows: 4, required: false },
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
    <textarea
      :id="id"
      v-model="value"
      :rows="props.rows"
      :placeholder="props.placeholder"
      :maxlength="props.maxlength"
      :class="['field resize-y', props.error ? 'border-red-500/70' : '']"
    />
    <p v-if="props.error" class="mt-1 text-xs text-red-700">{{ props.error }}</p>
    <p v-else-if="props.hint" class="mt-1 text-xs text-slate-500">{{ props.hint }}</p>
  </div>
</template>
