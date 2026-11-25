<script setup lang="ts">
import AppButton from '@/components/common/AppButton.vue'
import AppIcon from '@/components/common/AppIcon.vue'
</script>

<template>
  <div class="flex min-h-[60vh] flex-col items-center justify-center text-center">
    <div class="mb-4 rounded-full border border-red-500/30 bg-red-500/10 p-4 text-red-700">
      <AppIcon name="ban" :size="28" />
    </div>
    <h1 class="text-xl font-semibold text-slate-900">Access denied</h1>
    <p class="mt-2 max-w-md text-sm text-slate-600">
      Your role does not include the permission needed for this page. The server enforces the same rule, so this is not
      only a menu restriction.
    </p>
    <AppButton class="mt-5" variant="secondary" icon="arrow-left" @click="$router.push('/dashboard')">Back to dashboard</AppButton>
  </div>
</template>
