<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AuthLayout from '@/layouts/AuthLayout.vue'
import AppButton from '@/components/common/AppButton.vue'
import AppInput from '@/components/common/AppInput.vue'
import { authApi } from '@/services/api'
import { ApiError, apiErrorMessage } from '@/services/http'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const form = reactive({ token: typeof route.query.token === 'string' ? route.query.token : '', password: '', confirm: '' })
const errors = reactive<Record<string, string>>({})
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  errors.token = form.token ? '' : 'Enter the reset token from your email.'
  errors.password = form.password.length >= 12 ? '' : 'Use at least 12 characters.'
  errors.confirm = form.confirm === form.password ? '' : 'Passwords do not match.'
  if (errors.token || errors.password || errors.confirm) return
  loading.value = true
  try {
    await authApi.resetPassword(form.token.trim(), form.password)
    ui.success('Password reset. Sign in with your new password.')
    router.push('/login')
  } catch (err) {
    error.value = err instanceof ApiError && Object.keys(err.errors).length
      ? Object.values(err.errors).flat().join(' ')
      : apiErrorMessage(err)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AuthLayout title="Choose a new password" subtitle="Password must be at least 12 characters with upper and lower case letters and a digit.">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <div v-if="error" class="rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-700" role="alert">{{ error }}</div>
      <AppInput v-model="form.token" label="Reset token" :error="errors.token" required />
      <AppInput v-model="form.password" label="New password" type="password" autocomplete="new-password" :error="errors.password" required />
      <AppInput v-model="form.confirm" label="Confirm new password" type="password" autocomplete="new-password" :error="errors.confirm" required />
      <AppButton type="submit" block :loading="loading">Set new password</AppButton>
    </form>
  </AuthLayout>
</template>
