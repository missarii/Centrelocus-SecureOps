<script setup lang="ts">
import AppIcon from '@/components/common/AppIcon.vue'
</script>

<template>
  <div class="flex min-h-screen flex-col items-center justify-center px-6 text-center">
    <div class="mb-4 rounded-full border border-ink-600 bg-ink-800 p-4 text-slate-600">
      <AppIcon name="search" :size="28" />
    </div>
    <p class="text-xs font-semibold uppercase tracking-[0.2em] text-brand-700">Error 404</p>
    <h1 class="mt-2 text-2xl font-semibold text-slate-900">Page not found</h1>
    <p class="mt-2 max-w-md text-sm text-slate-600">The page you requested does not exist or was moved.</p>
    <RouterLink to="/dashboard" class="mt-5 rounded-lg bg-brand-500 px-4 py-2 text-sm font-medium text-ink-950 hover:bg-brand-400">
      Return to dashboard
    </RouterLink>
  </div>
</template>
