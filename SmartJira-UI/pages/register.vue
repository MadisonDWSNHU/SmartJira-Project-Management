<script setup lang="ts">
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, ref } from 'vue'
import { navigateTo } from 'nuxt/app'
import { registerUser } from '@/services/users'
import { getRegisterErrorMessage } from '@/utils/LoginPage/auth-errors'
import {
  isPasswordValid,
  passwordValidationMessage,
} from '@/utils/LoginPage/password'
import { useNotifications } from '@/composables/useNotifications'

definePageMeta({ middleware: 'guest' })

const username = ref('')
const email = ref('')
const password = ref('')
const confirmPassword = ref('')

const loading = ref(false)
const error = ref('')
const { showSnackbar, snackbarMessage, snackbarType, notify } =
  useNotifications()

const MIN_USERNAME_LENGTH = 4

const passwordError = computed(() => {
  if (!password.value) return ''
  return isPasswordValid(password.value) ? '' : passwordValidationMessage
})

const confirmError = computed(() => {
  if (!confirmPassword.value) return ''
  return password.value === confirmPassword.value
    ? ''
    : 'Passwords do not match'
})

async function submit() {
  error.value = ''

  const nextUsername = username.value.trim()
  const nextEmail = email.value.trim()

  if (
    !nextUsername ||
    !nextEmail ||
    !password.value ||
    !confirmPassword.value
  ) {
    error.value = 'All fields are required.'
    return
  }

  if (nextUsername.length < MIN_USERNAME_LENGTH) {
    error.value = `Username does not meet requirements`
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
    await registerUser({
      username: nextUsername,
      email: nextEmail,
      password: password.value,
    })

    notify('Account created. You can sign in now.', 'success')
    await new Promise((resolve) => setTimeout(resolve, 1200))
    await navigateTo('/login')
  } catch (err: unknown) {
    notify(getRegisterErrorMessage(err), 'error')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <v-container fluid class="fill-height d-flex align-center justify-center">
    <v-row class="w-100" justify="center">
      <v-col cols="12" sm="8" md="4">
        <v-card class="pa-6">
          <h2 class="text-center mb-6">Create Account</h2>

          <v-text-field
            v-model="username"
            label="Username"
            variant="outlined"
            class="mb-4"
          />

          <v-text-field
            v-model="email"
            label="Email"
            type="email"
            variant="outlined"
            class="mb-4"
          />

          <v-text-field
            v-model="password"
            label="Password"
            type="password"
            variant="outlined"
            :error="Boolean(passwordError)"
            :error-messages="passwordError ? [passwordError] : []"
            class="mb-4"
          />

          <v-text-field
            v-model="confirmPassword"
            label="Confirm Password"
            type="password"
            variant="outlined"
            :error="Boolean(confirmError)"
            :error-messages="confirmError ? [confirmError] : []"
            class="mb-4"
            @keyup.enter="submit"
          />

          <ErrorSnackbar :message="error" />

          <v-btn
            class="purple-btn"
            size="large"
            block
            :loading="loading"
            @click="submit"
          >
            Register
          </v-btn>

          <div class="text-center mt-4">
            <button
              type="button"
              class="login-link"
              @click="navigateTo('/login')"
            >
              Back to login
            </button>
          </div>
        </v-card>
      </v-col>
    </v-row>
    <UniSnackbar v-model="showSnackbar" :type="snackbarType" timeout="3000">
      {{ snackbarMessage }}
    </UniSnackbar>
  </v-container>
</template>

<style scoped>
.login-link {
  background: none;
  border: none;
  padding: 0;
  color: rgb(var(--v-theme-primary));
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}

.purple-btn {
  background-color: #1f6da8;
  color: white;
}
</style>
