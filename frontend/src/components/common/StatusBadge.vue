<script setup lang="ts">
import AppBadge from './AppBadge.vue'
import { statusClass, titleCase } from '@/utils/format'

defineProps<{ status?: string | null }>()
</script>

<template>
  <AppBadge :label="titleCase(status)" :class="statusClass(status)" dot />
</template>
