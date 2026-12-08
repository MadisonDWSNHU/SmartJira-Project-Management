import { ref } from 'vue'

export const useNotifications = () => {
  const showSnackbar = ref(false)
  const snackbarMessage = ref('')
  const snackbarType = ref<'success' | 'error'>('success')

  const notify = (message: string, tone: 'success' | 'error') => {
    snackbarMessage.value = message
    snackbarType.value = tone
    showSnackbar.value = true
  }

  return {
    showSnackbar,
    snackbarMessage,
    snackbarType,
    notify,
  }
}
