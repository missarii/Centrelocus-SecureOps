import { ref, type Ref } from 'vue'
import { apiErrorMessage } from '@/services/http'

/** Small loading/error wrapper used by every view. */
export function useApi<T>(loader: () => Promise<T>, options: { immediate?: boolean } = {}) {
  const data = ref<T | null>(null) as Ref<T | null>
  const loading = ref(false)
  const error = ref('')
  let requestId = 0

  async function run(): Promise<T | null> {
    const current = ++requestId
    loading.value = true
    error.value = ''
    try {
      const result = await loader()
      if (current === requestId) data.value = result
      return result
    } catch (err) {
      if (current === requestId) error.value = apiErrorMessage(err)
      return null
    } finally {
      if (current === requestId) loading.value = false
    }
  }

  if (options.immediate !== false) run()

  return { data, loading, error, run }
}
