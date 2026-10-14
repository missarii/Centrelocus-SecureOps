import { defineStore } from 'pinia'
import { ref } from 'vue'
import { notificationsApi } from '@/services/api'

export const useNotificationStore = defineStore('notifications', () => {
  const unread = ref(0)
  let timer: number | undefined

  async function refresh() {
    try {
      const response = await notificationsApi.unreadCount()
      unread.value = response.data.unread
    } catch {
      // A failed badge refresh must not interrupt the page.
    }
  }

  function startPolling() {
    refresh()
    stopPolling()
    timer = window.setInterval(refresh, 60000)
  }

  function stopPolling() {
    if (timer) window.clearInterval(timer)
    timer = undefined
  }

  return { unread, refresh, startPolling, stopPolling }
})
