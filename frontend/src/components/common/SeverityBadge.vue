<script setup lang="ts">
import AppBadge from './AppBadge.vue'
import { severityClass, titleCase } from '@/utils/format'

defineProps<{ severity?: string | null }>()
</script>

<template>
  <AppBadge :label="titleCase(severity)" :class="severityClass(severity)" dot />
</template>
