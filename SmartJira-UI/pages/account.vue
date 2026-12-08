<script setup lang="ts">
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, ref } from 'vue'
import AppShell from '~/components/AppShell.vue'
import { useAuthStore } from '@/stores/auth'
import { resetUsername } from '@/services/users'
import { getUsernameErrorMessage } from '@/utils/LoginPage/auth-errors'
import { useNotifications } from '@/composables/useNotifications'

const auth = useAuthStore()
const username = computed(() => auth.username?.trim() || '')
const email = computed(() => auth.email?.trim() || '')
const role = computed(() => (auth.isAdmin ? 'Admin' : 'Non-admin'))

const newUsername = ref('')
const confirmUsername = ref('')
const saving = ref(false)
const error = ref('')
const { showSnackbar, snackbarMessage, snackbarType, notify } =
  useNotifications()

const MIN_USERNAME_LENGTH = 4

const submitUsernameChange = async () => {
  error.value = ''

  const nextUsername = newUsername.value.trim()
  const confirmValue = confirmUsername.value.trim()
  if (!nextUsername || !confirmValue) {
    error.value = 'Please enter and confirm your new username.'
    return
  }
  if (nextUsername.length < MIN_USERNAME_LENGTH) {
    error.value = `Username does not meet requirements.`
    return
  }
  if (nextUsername !== confirmValue) {
    error.value = 'Usernames do not match.'
    return
  }

  saving.value = true
  try {
    await resetUsername(nextUsername)
    await auth.refreshProfile()
    newUsername.value = ''
    confirmUsername.value = ''
    notify('Username changed successfully.', 'success')
  } catch (err: unknown) {
    notify(getUsernameErrorMessage(err), 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppShell title="Profile" subtitle="Update your account settings.">
    <v-card flat class="panel account-panel">
      <div class="account-grid">
        <section class="account-card">
          <h3>Account Details</h3>
          <div class="account-info">
            <div>
              <p class="label">Username</p>
              <p class="value">{{ username || '-' }}</p>
            </div>
            <div>
              <p class="label">Email</p>
              <p class="value">{{ email || '-' }}</p>
            </div>
            <div>
              <p class="label">Role</p>
              <p class="value">{{ role }}</p>
            </div>
          </div>
        </section>

        <section class="account-card">
          <h3>Reset Username</h3>
          <p class="muted">
            Enter your new username twice to confirm the update.
          </p>
          <div class="form-stack">
            <v-text-field
              v-model="newUsername"
              label="New Username"
              variant="outlined"
              class="account-input"
            />
            <v-text-field
              v-model="confirmUsername"
              label="Confirm Username"
              variant="outlined"
              class="account-input"
            />
            <ErrorSnackbar :message="error" />
            <v-btn
              class="account-btn"
              size="large"
              :loading="saving"
              @click="submitUsernameChange"
            >
              Reset Username
            </v-btn>
          </div>
        </section>
      </div>
    </v-card>

    <UniSnackbar v-model="showSnackbar" :type="snackbarType" timeout="3000">
      {{ snackbarMessage }}
    </UniSnackbar>
  </AppShell>
</template>

<style scoped>
.account-panel {
  padding: 1.5rem 1.75rem;
  background: linear-gradient(
    150deg,
    rgba(20, 82, 126, 0.85),
    rgba(8, 41, 68, 0.92)
  );
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  box-shadow: 0 24px 50px rgba(8, 6, 16, 0.45);
  color: #eef7ff;
}

.account-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 1.5rem;
}

.account-card {
  background: rgba(7, 31, 52, 0.7);
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  padding: 1.25rem;
  min-height: 220px;
}

.account-card h3 {
  margin: 0 0 0.75rem;
  color: #f8fcff;
}

.account-info {
  display: grid;
  gap: 1rem;
}

.label {
  margin: 0;
  font-size: 0.8rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.5);
}

.value {
  margin: 0.35rem 0 0;
  font-weight: 700;
  color: #eef7ff;
}

.muted {
  color: rgba(255, 255, 255, 0.65);
  margin: 0 0 1rem;
}

.form-stack {
  display: grid;
  gap: 0.75rem;
}

.account-input :deep(input) {
  color: #f6fbff;
}

.account-btn {
  background: #155987;
  color: #f8fcff;
}

.account-btn:hover {
  background: #0f4f7d;
}

@media (max-width: 980px) {
  .account-grid {
    grid-template-columns: 1fr;
  }
}
</style>
