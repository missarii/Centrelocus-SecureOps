<script setup lang="ts">
import { ref } from 'vue'
import AuthLayout from '@/layouts/AuthLayout.vue'
import AppButton from '@/components/common/AppButton.vue'
import AppInput from '@/components/common/AppInput.vue'
import AppIcon from '@/components/common/AppIcon.vue'
import { authApi } from '@/services/api'
import { apiErrorMessage } from '@/services/http'

const email = ref('')
const loading = ref(false)
const sent = ref(false)
const error = ref('')
const devToken = ref('')

async function submit() {
  error.value = ''
  if (!email.value.trim()) {
    error.value = 'Enter your work email.'
    return
  }
  loading.value = true
  try {
    const response = await authApi.forgotPassword(email.value.trim())
    sent.value = true
    devToken.value = response.data?.reset_token || ''
  } catch (err) {
    error.value = apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout title="Reset your password" subtitle="We will send a single-use reset token to your work email.">
    <div v-if="sent" class="space-y-4">
      <div class="flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
        <AppIcon name="check" :size="15" class="mt-0.5" />
        <span>If that account exists, a reset message is on its way. The token expires shortly and works once.</span>
      </div>
      <div v-if="devToken" class="rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-3 text-xs text-yellow-800">
        <p class="font-semibold">Development mode reset token</p>
        <p class="mt-1 break-all font-mono text-[11px]">{{ devToken }}</p>
        <RouterLink :to="{ name: 'reset-password', query: { token: devToken } }" class="mt-2 inline-block underline">
          Continue to reset password
        </RouterLink>
      </div>
      <AppButton variant="secondary" block @click="$router.push('/login')">Back to sign in</AppButton>
    </div>
    <form v-else class="space-y-4" novalidate @submit.prevent="submit">
      <div v-if="error" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700" role="alert">{{ error }}</div>
      <AppInput v-model="email" label="Work email" type="email" autocomplete="username" placeholder="name@centrelocus.com" required />
      <AppButton type="submit" block :loading="loading">Send reset instructions</AppButton>
      <RouterLink to="/login" class="block text-center text-xs text-slate-600 hover:text-slate-800">Back to sign in</RouterLink>
    </form>
  </AuthLayout>
</template>
