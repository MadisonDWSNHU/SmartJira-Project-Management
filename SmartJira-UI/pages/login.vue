<script setup lang="ts">
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, ref } from 'vue'
import { navigateTo, useRoute } from 'nuxt/app'
import { getLoginRedirect } from '@/utils/LoginPage/login-redirect'
import { useAuthStore } from '~/stores/auth'
import ResetPasswordDialog from '~/components/LoginPage/ResetPasswordDialog.vue'
import { loginUser } from '@/services/auth'
import { registerUser } from '@/services/users'
import {
  getLoginErrorMessage,
  getRegisterErrorMessage,
} from '@/utils/LoginPage/auth-errors'
import {
  isPasswordValid,
  passwordValidationMessage,
} from '@/utils/LoginPage/password'
import { useNotifications } from '@/composables/useNotifications'

definePageMeta({ middleware: 'guest' })

const route = useRoute()
const auth = useAuthStore()
const showResetPassword = ref(false)
const { showSnackbar, snackbarMessage, snackbarType, notify } =
  useNotifications()

/* LOGIN STATE */
const identifier = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)
const showLoginPassword = ref(false)

/* REGISTER MODAL STATE */
const showRegister = ref(false)
const registerUsername = ref('')
const registerEmail = ref('')
const registerPassword = ref('')
const registerConfirmPassword = ref('')
const registerError = ref('')
const registerLoading = ref(false)
const showRegisterPassword = ref(false)
const showRegisterConfirmPassword = ref(false)
const MIN_USERNAME_LENGTH = 4

const registerPasswordError = computed(() => {
  if (!registerPassword.value) return ''
  return isPasswordValid(registerPassword.value)
    ? ''
    : passwordValidationMessage
})

const registerConfirmError = computed(() => {
  if (!registerConfirmPassword.value) return ''
  return registerPassword.value === registerConfirmPassword.value
    ? ''
    : 'Passwords do not match'
})

/* LOGIN */
async function submit() {
  if (loading.value) return
  error.value = ''
  if (!identifier.value.trim() || !password.value) {
    error.value = 'Username/email and password are required.'
    return
  }

  loading.value = true
  try {
    const { access_token, refresh_token } = await loginUser(
      identifier.value.trim(),
      password.value,
    ).finally(() => {
      password.value = ''
      showLoginPassword.value = false
    })
    await auth.startSession(access_token, refresh_token)
    await navigateTo(
      getLoginRedirect(route.query.returnUrl ?? route.query.redirect),
      { replace: true },
    )
  } catch (err: unknown) {
    notify(getLoginErrorMessage(err), 'error')
  } finally {
    loading.value = false
  }
}

/* REGISTER */
async function submitRegister() {
  if (registerLoading.value) return
  registerError.value = ''

  if (!registerUsername.value.trim()) {
    registerError.value = 'Username required'
    return
  }

  if (registerUsername.value.trim().length < MIN_USERNAME_LENGTH) {
    registerError.value = `Username does not meet requirements.`
    return
  }

  if (!registerEmail.value.trim()) {
    registerError.value = 'Email required'
    return
  }

  if (!registerPassword.value || !registerConfirmPassword.value) {
    registerError.value = 'Password and confirmation are required'
    return
  }

  if (registerPasswordError.value) {
    registerError.value = registerPasswordError.value
    return
  }

  if (registerConfirmError.value) {
    registerError.value = registerConfirmError.value
    return
  }

  registerLoading.value = true

  try {
    await registerUser({
      username: registerUsername.value.trim(),
      email: registerEmail.value.trim(),
      password: registerPassword.value,
    })

    notify('Account created. You can sign in now.', 'success')
    setTimeout(() => {
      showRegister.value = false
      registerUsername.value = ''
      registerEmail.value = ''
      registerPassword.value = ''
      registerConfirmPassword.value = ''
    }, 1200)
  } catch (err: unknown) {
    notify(getRegisterErrorMessage(err), 'error')
  } finally {
    registerLoading.value = false
  }
}
</script>

<template>
  <v-container fluid class="login-root pa-0">
    <v-row no-gutters class="fill-height">
      <!-- LEFT BRAND PANEL -->
      <v-col cols="12" md="6" class="brand-panel">
        <div class="brand-content">
          <img
            src="/smartjira-logo.png"
            class="brand-logo"
            alt="SmartJira logo"
          />

          <h2 class="brand-title">SYNC AND TRACK DATA WITH SMARTJIRA</h2>

          <p class="brand-text">
            Track progress, tasks, and sync schedules for your mock Jira projects.
          </p>

          <span class="brand-footer"
            >© 2026 SmartJira. All rights reserved</span
          >
        </div>
      </v-col>

      <!-- RIGHT LOGIN PANEL -->
      <v-col cols="12" md="6" class="form-panel">
        <v-card flat class="login-card">
          <div class="text-center mb-6">
            <img src="/smartjira-logo.png" class="login-logo" />
            <h3 class="mt-4">Welcome!</h3>
          </div>

          <v-text-field
            v-model="identifier"
            label="Username or Email"
            prepend-inner-icon="mdi-account"
            variant="outlined"
            class="mb-4"
          />

          <v-text-field
            v-model="password"
            label="Password"
            :type="showLoginPassword ? 'text' : 'password'"
            prepend-inner-icon="mdi-lock"
            :append-inner-icon="showLoginPassword ? 'mdi-eye-off' : 'mdi-eye'"
            variant="outlined"
            class="mb-2"
            @click:append-inner="showLoginPassword = !showLoginPassword"
          />

          <ErrorSnackbar :message="error" />

          <div class="text-right mb-4">
            <button
              type="button"
              class="reset-password"
              @click="showResetPassword = true"
            >
              Reset Password
            </button>
          </div>

          <v-btn
            class="purple-btn"
            size="large"
            block
            :loading="loading"
            @click="submit"
          >
            Submit
          </v-btn>

          <div class="signup-text">
            <span>Don't have an account?</span>
            <a class="signup-link" @click.prevent="showRegister = true">
              Sign up now.
            </a>
          </div>
        </v-card>
      </v-col>
    </v-row>

    <!-- REGISTER MODAL -->
    <v-dialog v-model="showRegister" max-width="420">
      <v-card class="pa-6">
        <h2 class="text-center mb-6">Create Account</h2>

        <v-text-field
          v-model="registerUsername"
          label="Username"
          variant="outlined"
          class="mb-4"
        />

        <v-text-field
          v-model="registerEmail"
          label="Email"
          type="email"
          variant="outlined"
          class="mb-4"
        />

        <v-text-field
          v-model="registerPassword"
          label="Password"
          :type="showRegisterPassword ? 'text' : 'password'"
          :append-inner-icon="showRegisterPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(registerPasswordError)"
          :error-messages="registerPasswordError ? [registerPasswordError] : []"
          class="mb-4"
          @click:append-inner="showRegisterPassword = !showRegisterPassword"
        />

        <v-text-field
          v-model="registerConfirmPassword"
          label="Confirm Password"
          :type="showRegisterConfirmPassword ? 'text' : 'password'"
          :append-inner-icon="
            showRegisterConfirmPassword ? 'mdi-eye-off' : 'mdi-eye'
          "
          variant="outlined"
          :error="Boolean(registerConfirmError)"
          :error-messages="registerConfirmError ? [registerConfirmError] : []"
          class="mb-4"
          @click:append-inner="
            showRegisterConfirmPassword = !showRegisterConfirmPassword
          "
        />

        <ErrorSnackbar :message="registerError" />

        <v-btn
          class="purple-btn"
          size="large"
          block
          :loading="registerLoading"
          @click="submitRegister"
        >
          Register
        </v-btn>
      </v-card>
    </v-dialog>
    <ResetPasswordDialog v-model="showResetPassword" />
    <UniSnackbar v-model="showSnackbar" :type="snackbarType" timeout="3000">
      {{ snackbarMessage }}
    </UniSnackbar>
  </v-container>
</template>

<style scoped>
.login-root {
  height: 100vh;
}

/* LEFT PANEL */

.brand-panel {
  background: radial-gradient(
    circle at 20% 25%,
    #d8ecff 0%,
    #9dccf4 34%,
    #6fa6d8 66%,
    #477fb6 100%
  );
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 4rem;
  position: relative;
  overflow: hidden;
  isolation: isolate;
}

.brand-panel::before {
  content: '';
  position: absolute;
  inset: -10%;
  background:
    radial-gradient(
      ellipse at 25% 25%,
      rgba(255, 255, 255, 0.16),
      rgba(255, 255, 255, 0) 38%
    ),
    radial-gradient(
      ellipse at 80% 80%,
      rgba(255, 255, 255, 0.12),
      rgba(255, 255, 255, 0) 42%
    ),
    repeating-radial-gradient(
      circle at 30% 40%,
      rgba(255, 255, 255, 0.08) 0,
      rgba(255, 255, 255, 0.08) 2px,
      transparent 3px,
      transparent 14px
    ),
    repeating-linear-gradient(
      155deg,
      rgba(255, 255, 255, 0.04),
      rgba(255, 255, 255, 0.04) 2px,
      transparent 4px,
      transparent 18px
    );
  opacity: 0.65;
  mix-blend-mode: screen;
  pointer-events: none;
}

.brand-content {
  max-width: 420px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.15rem;
  position: relative;
  z-index: 1;
}

.brand-logo {
  width: 380px;
  max-width: 100%;
  margin-bottom: 0.75rem;
}

.brand-title {
  margin: 0;
  font-weight: 700;
  line-height: 1.05;
}

.brand-text {
  margin: 0.25rem 0 2rem 0;
  opacity: 0.9;
}

.brand-footer {
  font-size: 0.8rem;
  opacity: 0.7;
}

/* RIGHT PANEL */

.form-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  background:
    radial-gradient(
      circle at 78% 18%,
      rgba(186, 220, 250, 0.65),
      transparent 32%
    ),
    linear-gradient(145deg, #edf7ff 0%, #c9e5fa 48%, #91bee2 100%);
}

.login-card {
  width: 100%;
  max-width: 420px;
  padding: 3rem;
  background: rgba(238, 247, 255, 0.92);
  color: #123a5c;
  box-shadow: 0 24px 60px rgba(33, 93, 143, 0.2);
}

.login-logo {
  width: 200px;
  max-width: 90%;
}

/* BUTTON */

.purple-btn {
  background-color: #1f6da8;
  color: white;
}

.purple-btn:hover {
  background-color: #155987;
}

/* LINKS */

.reset-password {
  background: none;
  border: none;
  padding: 0;
  font-family: inherit;
  cursor: pointer;
  font-size: 0.85rem;
  color: #1f5f92;
  text-decoration: none;
}

.signup-text {
  margin-top: 1.5rem;
  text-align: center;
  font-size: 0.9rem;
  color: #315a78;
}

.signup-link {
  margin-left: 0.25rem;
  color: #1f6da8;
  font-weight: 500;
  cursor: pointer;
}

.signup-link:hover {
  text-decoration: underline;
}

.login-card :deep(.v-field) {
  background: rgba(255, 255, 255, 0.74);
  color: #123a5c;
}

.login-card :deep(.v-field__outline) {
  color: rgba(31, 109, 168, 0.72);
}

.login-card :deep(.v-label),
.login-card :deep(.v-field__input),
.login-card :deep(.v-icon) {
  color: #315a78;
}
</style>
