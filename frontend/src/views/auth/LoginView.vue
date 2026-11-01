<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from '@/layouts/AuthLayout.vue'
import AppButton from '@/components/common/AppButton.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import { useAuthStore } from '@/stores/auth'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()
const router = useRouter()
const route = useRoute()

const form = reactive({ email: '', password: '', totp: '' })
const errors = reactive<Record<string, string>>({})
const formError = ref('')
const needsMfa = ref(false)

async function submit() {
  errors.email = form.email ? '' : 'Enter your work email.'
  errors.password = form.password ? '' : 'Enter your password.'
  formError.value = ''
  if (errors.email || errors.password) return
  try {
    await auth.login(form.email.trim(), form.password, needsMfa.value ? form.totp : undefined)
    ui.success('Signed in. Loading your security workspace.')
    const next = typeof route.query.next === 'string' ? route.query.next : '/dashboard'
    router.push(next.startsWith('/') ? next : '/dashboard')
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401 && error.message.toLowerCase().includes('multi-factor')) {
        needsMfa.value = true
        formError.value = 'Enter the 6-digit code from your authenticator app.'
        return
      }
      formError.value = error.message
    } else {
      formError.value = apiErrorMessage(error)
    }
  }
}
</script>

<template>
  <AuthLayout title="Sign in to SecureOps" subtitle="Use your Centrelocus work account. Access is logged and monitored.">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <div v-if="formError" class="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700" role="alert">
        <AppIcon name="alert-circle" :size="15" class="mt-0.5" />
        <span>{{ formError }}</span>
      </div>
      <AppInput v-model="form.email" label="Work email" type="email" autocomplete="username" placeholder="name@centrelocus.com" :error="errors.email" required />
      <AppInput v-model="form.password" label="Password" type="password" autocomplete="current-password" placeholder="Your password" :error="errors.password" required />
      <AppInput
        v-if="needsMfa"
        v-model="form.totp"
        label="Authenticator code"
        inputmode="numeric"
        autocomplete="one-time-code"
        placeholder="123456"
        hint="Open your authenticator app and enter the current code."
      />
      <div class="flex items-center justify-between text-xs">
        <RouterLink to="/forgot-password" class="link">Forgot your password?</RouterLink>
        <span class="flex items-center gap-1 text-slate-500"><AppIcon name="lock" :size="12" /> TLS protected</span>
      </div>
      <AppButton type="submit" block :loading="auth.loading">Sign in</AppButton>
    </form>
    <p class="mt-6 text-[11px] leading-relaxed text-slate-500">
      Multi-factor authentication can be enabled from your profile after sign-in. Contact the security team if your
      account is locked or you need access.
    </p>
  </AuthLayout>
</template>
