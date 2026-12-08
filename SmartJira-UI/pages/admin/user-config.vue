<script setup lang="ts">
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import { computed, ref, watch } from 'vue'
import { useRoute } from '#app'
import AppShell from '~/components/AppShell.vue'
import { getAdminErrorMessage } from '@/utils/AdminPage/admin-errors'
import {
  getUserByQuery,
  resetUserPassword,
  updateUserByEmail,
} from '@/services/users'
import {
  isPasswordValid,
  passwordValidationMessage,
} from '@/utils/LoginPage/password'

definePageMeta({
  middleware: 'admin',
})

type UserRecord = {
  id: number
  username: string
  email: string
  users_admin: boolean
}

const route = useRoute()
const userIdParam = computed(() =>
  typeof route.query.user_id === 'string' ? route.query.user_id.trim() : '',
)

const user = ref<UserRecord | null>(null)
const originalEmail = ref('')
const loading = ref(false)
const error = ref('')
const updateError = ref('')
const updating = ref(false)
const updateSuccess = ref(false)
const updateMessage = ref('')

const newUsername = ref('')
const newEmail = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const roleSelection = ref<'Admin' | 'Non-admin'>('Non-admin')
const showPassword = ref(false)
const showConfirmPassword = ref(false)

const isUserRecord = (data: unknown): data is UserRecord => {
  if (!data || typeof data !== 'object' || Array.isArray(data)) return false
  const record = data as Record<string, unknown>
  return (
    typeof record.id === 'number' &&
    typeof record.username === 'string' &&
    typeof record.email === 'string' &&
    typeof record.users_admin === 'boolean'
  )
}

const fetchUser = async () => {
  user.value = null
  originalEmail.value = ''

  if (!userIdParam.value) {
    error.value = 'Cannot find user.'
    return
  }

  if (!/^[0-9]+$/.test(userIdParam.value)) {
    error.value = 'Cannot find user.'
    return
  }

  loading.value = true
  error.value = ''
  try {
    const records = await getUserByQuery({ user_id: Number(userIdParam.value) })
    const data = records.find(
      (record) => record.id === Number(userIdParam.value),
    )
    if (!isUserRecord(data)) {
      error.value = 'User not found.'
      return
    }

    user.value = data
    originalEmail.value = user.value.email
    roleSelection.value = user.value.users_admin ? 'Admin' : 'Non-admin'
  } catch (err: unknown) {
    error.value = getAdminErrorMessage(err, 'Unable to load user.')
  } finally {
    loading.value = false
  }
}

watch(
  userIdParam,
  () => {
    fetchUser()
  },
  { immediate: true },
)

const validationError = computed(() => {
  if (!newPassword.value && !confirmPassword.value) return ''
  if (newPassword.value.length > 0 && !isPasswordValid(newPassword.value)) {
    return passwordValidationMessage
  }
  if (
    confirmPassword.value.length > 0 &&
    newPassword.value !== confirmPassword.value
  ) {
    return 'Passwords do not match!'
  }
  return ''
})

const submitUpdate = async () => {
  updateError.value = ''
  updateSuccess.value = false

  if (validationError.value) {
    updateError.value = validationError.value
    return
  }

  if (!user.value) return
  const updates: {
    username?: string
    email?: string
    users_admin?: boolean
  } = {}
  if (
    newUsername.value.trim() &&
    newUsername.value.trim() !== user.value.username
  ) {
    updates.username = newUsername.value.trim()
  }
  if (newEmail.value.trim() && newEmail.value.trim() !== user.value.email) {
    updates.email = newEmail.value.trim()
  }
  const roleValue = roleSelection.value === 'Admin'
  if (
    (roleValue && user.value.users_admin !== true) ||
    (!roleValue && user.value.users_admin !== false)
  ) {
    updates.users_admin = roleValue
  }

  const wantsPasswordReset = Boolean(newPassword.value)
  if (Object.keys(updates).length === 0 && !wantsPasswordReset) {
    updateError.value = 'No changes to update.'
    return
  }

  updating.value = true
  try {
    const updateActions: string[] = []
    if (Object.keys(updates).length > 0) {
      const targetEmail = originalEmail.value || user.value.email
      await updateUserByEmail(targetEmail, updates)
      updateActions.push('profile')
    }

    if (wantsPasswordReset) {
      const userId = Number(user.value.id)
      if (Number.isNaN(userId)) {
        updateError.value = 'Unable to reset password.'
        return
      }
      await resetUserPassword(userId, newPassword.value)
      updateActions.push('password')
    }

    await fetchUser()
    newUsername.value = ''
    newEmail.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    updateMessage.value =
      updateActions.length === 1
        ? `${updateActions[0]} updated successfully.`
        : 'Profile and password updated successfully.'
    updateSuccess.value = true
  } catch (err: unknown) {
    updateError.value = getAdminErrorMessage(err, 'Unable to update user.')
  } finally {
    updating.value = false
  }
}
</script>

<template>
  <AppShell title="User Configuration" subtitle="Manage this user account.">
    <template #header-actions>
      <v-btn
        class="back-btn"
        variant="outlined"
        @click="$router.push('/admin/admin-config')"
      >
        Back to Users
      </v-btn>
    </template>
    <v-card flat class="panel admin-panel">
      <div v-if="loading" class="muted">Loading user...</div>
      <ErrorSnackbar :message="error" />

      <div v-if="user" class="user-layout">
        <section class="user-card">
          <h3>Current User</h3>
          <div class="user-info">
            <div>
              <p class="label">Username</p>
              <p class="value">{{ user.username || '-' }}</p>
            </div>
            <div>
              <p class="label">Email</p>
              <p class="value">{{ user.email || '-' }}</p>
            </div>
            <div>
              <p class="label">Role</p>
              <p class="value">
                {{ user.users_admin ? 'Admin' : 'Non-admin' }}
              </p>
            </div>
          </div>
        </section>

        <section class="user-card">
          <h3>Update User</h3>
          <div class="form-stack">
            <v-text-field
              v-model="newUsername"
              label="Update Username"
              variant="outlined"
            />
            <v-text-field
              v-model="newEmail"
              label="Update Email"
              type="email"
              variant="outlined"
            />
            <v-text-field
              v-model="newPassword"
              label="Reset Password"
              :type="showPassword ? 'text' : 'password'"
              :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
              variant="outlined"
              :error="Boolean(validationError)"
              @click:append-inner="showPassword = !showPassword"
            />
            <v-text-field
              v-model="confirmPassword"
              label="Confirm Password"
              :type="showConfirmPassword ? 'text' : 'password'"
              :append-inner-icon="
                showConfirmPassword ? 'mdi-eye-off' : 'mdi-eye'
              "
              variant="outlined"
              :error="Boolean(validationError)"
              @click:append-inner="showConfirmPassword = !showConfirmPassword"
            />
            <ErrorSnackbar :message="validationError || updateError" />
            <div class="role-row">
              <v-btn
                variant="outlined"
                :class="{ active: roleSelection === 'Admin' }"
                @click="roleSelection = 'Admin'"
              >
                Admin
              </v-btn>
              <v-btn
                variant="outlined"
                :class="{ active: roleSelection === 'Non-admin' }"
                @click="roleSelection = 'Non-admin'"
              >
                Non-Admin
              </v-btn>
            </div>
            <v-btn
              class="update-btn"
              size="large"
              :loading="updating"
              @click="submitUpdate"
            >
              Update User?
            </v-btn>
          </div>
        </section>
      </div>
    </v-card>

    <UniSnackbar v-model="updateSuccess" type="success" timeout="3000">
      {{ updateMessage }}
    </UniSnackbar>
  </AppShell>
</template>

<style scoped>
.admin-panel {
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

.user-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 1.5rem;
}

.user-card {
  background: rgba(7, 31, 52, 0.7);
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.06);
  padding: 1.25rem;
}

.user-card h3 {
  margin: 0 0 0.75rem;
  color: #f8fcff;
}

.user-info {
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

.form-stack {
  display: grid;
  gap: 0.75rem;
}

.role-row {
  display: flex;
  gap: 0.5rem;
}

.role-row .active {
  background: linear-gradient(
    135deg,
    rgba(58, 145, 208, 0.85),
    rgba(31, 109, 168, 0.85)
  );
  border-color: rgba(255, 255, 255, 0.85);
  color: #ffffff;
  box-shadow: 0 12px 24px rgba(10, 55, 91, 0.55);
}

.update-btn {
  background: #155987;
  color: #f8fcff;
}

.update-btn:hover {
  background: #0f4f7d;
}

.back-btn {
  border-color: rgba(185, 220, 246, 0.65);
  color: #eef7ff;
  background: rgba(20, 82, 126, 0.5);
}

.back-btn:hover {
  background: rgba(31, 109, 168, 0.7);
}

.muted {
  color: rgba(255, 255, 255, 0.65);
  margin: 0.35rem 0 0;
}

@media (max-width: 980px) {
  .user-layout {
    grid-template-columns: 1fr;
  }
}
</style>
