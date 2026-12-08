<script setup lang="ts">
import { getApiErrorMessage } from '@/utils/Universal/api-errors'
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, ref, watch } from 'vue'
import { confirmPasswordReset, requestPasswordReset } from '@/services/users'
import {
  isPasswordValid,
  passwordValidationMessage,
} from '@/utils/LoginPage/password'
import { getRateLimitMessage } from '@/utils/LoginPage/auth-errors'

const modelValue = defineModel<boolean>()

const email = ref('')
const code = ref('')
const newPassword = ref('')
const confirmPassword = ref('')

const showPassword = ref(false)
const showConfirmPassword = ref(false)

const step = ref<'request' | 'confirm'>('request')
const loading = ref(false)
const error = ref('')
const showSnackbar = ref(false)
const snackbarMessage = ref('')
const snackbarType = ref<'success' | 'error'>('success')

type ApiError = {
  response?: {
    status?: number
  }
}

const passwordError = computed(() => {
  if (!newPassword.value) return ''
  return isPasswordValid(newPassword.value) ? '' : passwordValidationMessage
})

const confirmError = computed(() => {
  if (!confirmPassword.value) return ''
  return newPassword.value === confirmPassword.value
    ? ''
    : 'Passwords do not match'
})

const notify = (message: string, tone: 'success' | 'error') => {
  snackbarMessage.value = message
  snackbarType.value = tone
  showSnackbar.value = true
}

const getRequestErrorMessage = (err: unknown) => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  const status = (err as ApiError | null | undefined)?.response?.status

  switch (status) {
    case 422:
      return 'Please enter a valid email address.'
    case 429:
      return getRateLimitMessage(
        err,
        'Too many reset requests. Please wait and try again.',
      )
    case 500:
    case 502:
    case 503:
      return 'Password reset is unavailable right now. Please try again later.'
    default:
      return 'Unable to send the reset code right now. Please try again.'
  }
}

const getConfirmErrorMessage = (err: unknown) => {
  const apiMessage = getApiErrorMessage(err, '')
  if (apiMessage) return apiMessage
  const status = (err as ApiError | null | undefined)?.response?.status

  switch (status) {
    case 400:
    case 401:
    case 404:
      return 'That reset code is invalid or expired.'
    case 422:
      return 'Please check the reset code and password requirements.'
    case 429:
      return getRateLimitMessage(
        err,
        'Too many reset requests. Please wait and try again.',
      )
    case 500:
    case 502:
    case 503:
      return 'Password reset is unavailable right now. Please try again later.'
    default:
      return 'Unable to reset the password right now. Please try again.'
  }
}

watch(modelValue, (open) => {
  if (!open) reset()
})

function reset() {
  email.value = ''
  code.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  showPassword.value = false
  showConfirmPassword.value = false
  step.value = 'request'
  error.value = ''
}

async function requestCode() {
  if (loading.value) return
  error.value = ''

  if (!email.value.trim()) {
    error.value = 'Email is required'
    return
  }

  loading.value = true
  try {
    await requestPasswordReset(email.value)
    step.value = 'confirm'
    notify(
      'If the account exists, a reset code will be sent to your email.',
      'success',
    )
  } catch (err: unknown) {
    notify(getRequestErrorMessage(err), 'error')
  } finally {
    loading.value = false
  }
}

async function confirmReset() {
  if (loading.value) return
  error.value = ''

  if (!code.value.trim()) {
    error.value = 'Reset code is required'
    return
  }

  if (!newPassword.value) {
    error.value = 'New password is required'
    return
  }

  if (!confirmPassword.value) {
    error.value = 'Please confirm your new password'
    return
  }

  if (passwordError.value) {
    error.value = passwordError.value
    return
  }

  if (confirmError.value) {
    error.value = confirmError.value
    return
  }

  loading.value = true
  try {
    await confirmPasswordReset(code.value.trim(), newPassword.value)
    notify('Password reset successfully. You can now sign in.', 'success')
    setTimeout(() => {
      modelValue.value = false
    }, 1200)
  } catch (err: unknown) {
    notify(getConfirmErrorMessage(err), 'error')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <v-dialog v-model="modelValue" max-width="420">
    <v-card class="pa-6">
      <h2 class="text-center mb-6">
        {{ step === 'request' ? 'Reset Password' : 'Enter Reset Code' }}
      </h2>

      <!-- REQUEST STEP -->
      <v-text-field
        v-if="step === 'request'"
        v-model="email"
        label="Email"
        type="email"
        variant="outlined"
        class="mb-4"
      />

      <!-- CONFIRM STEP -->
      <template v-else>
        <p class="mb-4">
          If the account exists, a reset code will be sent to your email. Enter
          the code below when it arrives.
        </p>
        <v-text-field
          v-model="code"
          label="Reset Code"
          variant="outlined"
          class="mb-4"
        />

        <v-text-field
          v-model="newPassword"
          label="New Password"
          :type="showPassword ? 'text' : 'password'"
          :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(passwordError)"
          :error-messages="passwordError ? [passwordError] : []"
          class="mb-4"
          @click:append-inner="showPassword = !showPassword"
        />

        <v-text-field
          v-model="confirmPassword"
          label="Confirm Password"
          :type="showConfirmPassword ? 'text' : 'password'"
          :append-inner-icon="showConfirmPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(confirmError)"
          :error-messages="confirmError ? [confirmError] : []"
          class="mb-4"
          @click:append-inner="showConfirmPassword = !showConfirmPassword"
        />
      </template>

      <!-- ERROR -->
      <ErrorSnackbar :message="error" />

      <v-btn
        class="purple-btn"
        block
        :loading="loading"
        @click="step === 'request' ? requestCode() : confirmReset()"
      >
        {{ step === 'request' ? 'Send Code' : 'Reset Password' }}
      </v-btn>
    </v-card>
  </v-dialog>
  <UniSnackbar v-model="showSnackbar" :type="snackbarType" timeout="3000">
    {{ snackbarMessage }}
  </UniSnackbar>
</template>

<style scoped>
.purple-btn {
  background-color: #1f6da8;
  color: white;
}
</style>
