<script setup lang="ts">
defineProps<{ title: string; subtitle?: string }>()
</script>

<template>
  <div class="flex min-h-screen">
    <div class="relative hidden w-1/2 flex-col justify-between overflow-hidden border-r border-brand-100 bg-white/60 p-10 backdrop-blur lg:flex">
      <div class="absolute inset-0 bg-grid-fade" aria-hidden="true" />
      <div class="pointer-events-none absolute -left-20 top-24 h-64 w-64 animate-float-slow rounded-full bg-brand-500/20 blur-3xl" aria-hidden="true" />
      <div class="pointer-events-none absolute -right-16 bottom-24 h-56 w-56 animate-float-slow rounded-full bg-accent-400/25 blur-3xl" style="animation-delay: 1.2s" aria-hidden="true" />
      <div class="relative">
        <div class="flex items-center gap-3">
          <img src="/logo.png" alt="Centrelocus" class="h-16 w-auto" />
          <span class="text-[11px] font-bold uppercase tracking-[0.26em]"><span class="gradient-text">SecureOps</span></span>
        </div>
        <h1 class="mt-16 max-w-md text-3xl font-bold leading-tight text-slate-900">
          One control plane for <span class="gradient-text">security operations.</span>
        </h1>
        <p class="mt-4 max-w-md text-sm leading-relaxed text-slate-600">
          Monitor assets, prioritize vulnerabilities, run authorized assessments, coordinate incident
          response and keep audit-ready evidence in one place.
        </p>
        <div class="mt-10 grid max-w-md grid-cols-2 gap-3 text-xs text-slate-600 stagger">
          <div class="rounded-2xl border border-white/70 bg-white/80 p-3 shadow-panel backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:shadow-lift">
            <p class="mb-1 font-semibold text-slate-800">Risk-based</p>
            Findings are scored and mapped to SLA deadlines.
          </div>
          <div class="rounded-2xl border border-white/70 bg-white/80 p-3 shadow-panel backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:shadow-lift">
            <p class="mb-1 font-semibold text-slate-800">Auditable</p>
            Hash-chained audit events for sensitive actions.
          </div>
          <div class="rounded-2xl border border-white/70 bg-white/80 p-3 shadow-panel backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:shadow-lift">
            <p class="mb-1 font-semibold text-slate-800">Safe by default</p>
            Scanning only on explicitly authorized assets.
          </div>
          <div class="rounded-2xl border border-white/70 bg-white/80 p-3 shadow-panel backdrop-blur transition-all duration-300 hover:-translate-y-1 hover:shadow-lift">
            <p class="mb-1 font-semibold text-slate-800">Evidence first</p>
            Controls and evidence are tracked, never self-certified.
          </div>
        </div>
      </div>
      <p class="relative text-[11px] text-slate-500">Internal platform · Authorized Centrelocus personnel only</p>
    </div>

    <div class="flex w-full flex-col justify-center px-5 py-10 sm:px-10 lg:w-1/2">
      <div class="mx-auto w-full max-w-md">
        <div class="mb-8 flex items-center gap-3 lg:hidden">
          <img src="/logo.png" alt="Centrelocus" class="h-12 w-auto" />
          <span class="text-[10px] font-bold uppercase tracking-[0.24em]"><span class="gradient-text">SecureOps</span></span>
        </div>
        <h2 class="text-2xl font-bold tracking-tight text-slate-900">{{ title }}</h2>
        <p v-if="subtitle" class="mt-1 text-sm text-slate-600">{{ subtitle }}</p>
        <div class="mt-7">
          <slot />
        </div>
      </div>
    </div>
  </div>
</template>
