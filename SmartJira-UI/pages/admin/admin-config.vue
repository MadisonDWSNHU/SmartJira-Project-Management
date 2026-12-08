<script setup lang="ts">
import ErrorSnackbar from '~/components/Universal/Uni-ErrorSnackbar.vue'
import UniSnackbar from '~/components/Universal/Uni-snackbar.vue'
import UniTablePanel from '~/components/Universal/Uni-TablePanel.vue'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from '#app'
import AppShell from '~/components/AppShell.vue'
import { useAuthStore } from '@/stores/auth'
import { getAdminErrorMessage } from '@/utils/AdminPage/admin-errors'
import {
  createUserAdmin,
  deleteUserByEmail,
  listUsers,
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

type UserCard = {
  id: number
  username: string
  email: string
  role: string
}

const auth = useAuthStore()
const users = ref<UserCard[]>([])
const loading = ref(false)
const error = ref('')
const showDeleted = ref(false)
const route = useRoute()
const router = useRouter()
const showCreate = ref(false)
const createUsername = ref('')
const createEmail = ref('')
const createPassword = ref('')
const createConfirmPassword = ref('')
const createRole = ref<'Admin' | 'Non-admin'>('Admin')
const createError = ref('')
const createLoading = ref(false)
const showCreated = ref(false)
const showUpdated = ref(false)
const showPassword = ref(false)
const showConfirmPassword = ref(false)
const selectedUser = ref<UserCard | null>(null)
const showDelete = ref(false)
const deleteError = ref('')
const deleteLoading = ref(false)
const showDeletedToast = ref(false)
const showEdit = ref(false)
const editUser = ref<UserCard | null>(null)
const editUsername = ref('')
const editEmail = ref('')
const editRole = ref<'Admin' | 'Non-admin'>('Non-admin')
const editPassword = ref('')
const editConfirmPassword = ref('')
const editError = ref('')
const editLoading = ref(false)
const showEditPassword = ref(false)
const showEditConfirmPassword = ref(false)
const adminCreateUsernameMinLength = 4

const fetchUsers = async () => {
  loading.value = true
  error.value = ''
  try {
    const data = await listUsers()
    const list = data
    const currentId = auth.userId ? String(auth.userId) : null

    users.value = list
      .map((user) => ({
        id: user.id,
        username: user.username,
        email: user.email,
        role: user.users_admin ? 'Admin' : 'Non-admin',
      }))
      .filter((user) => {
        return !(currentId && String(user.id) === currentId)
      })
  } catch (err: unknown) {
    error.value = getAdminErrorMessage(err, 'Unable to load users.')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchUsers()
  showDeleted.value = route.query.deleted === '1'
})

const isEmpty = computed(() => !loading.value && users.value.length === 0)
const openUser = (user: UserCard) => {
  const userId = String(user.id).trim()
  if (!userId) return
  router.push({ path: '/admin/user-config', query: { user_id: userId } })
}

const handleEditClick = (user: UserCard) => {
  editUser.value = user
  editUsername.value = user.username || ''
  editEmail.value = user.email || ''
  editRole.value = user.role === 'Admin' ? 'Admin' : 'Non-admin'
  editPassword.value = ''
  editConfirmPassword.value = ''
  editError.value = ''
  showEditPassword.value = false
  showEditConfirmPassword.value = false
  showEdit.value = true
}

const handleDeleteClick = (user: UserCard) => {
  selectedUser.value = user
  deleteError.value = ''
  showDelete.value = true
}

const resetCreateForm = () => {
  createUsername.value = ''
  createEmail.value = ''
  createPassword.value = ''
  createConfirmPassword.value = ''
  createRole.value = 'Admin'
  createError.value = ''
  showPassword.value = false
  showConfirmPassword.value = false
}

const openCreate = () => {
  resetCreateForm()
  showCreate.value = true
}

const validationError = computed(() => {
  if (
    createUsername.value.trim().length > 0 &&
    createUsername.value.trim().length < adminCreateUsernameMinLength
  ) {
    return `Username does not meet requirements.`
  }
  if (!createPassword.value && !createConfirmPassword.value) return ''
  if (
    createPassword.value.length > 0 &&
    !isPasswordValid(createPassword.value)
  ) {
    return passwordValidationMessage
  }
  if (
    createConfirmPassword.value.length > 0 &&
    createPassword.value !== createConfirmPassword.value
  ) {
    return 'Passwords do not match!'
  }
  return ''
})

const validateCreate = () => {
  createError.value = ''
  if (!createUsername.value.trim() || !createEmail.value.trim()) {
    createError.value = 'Username and email are required.'
    return false
  }
  if (validationError.value) {
    createError.value = validationError.value
    return false
  }
  return true
}

const submitCreate = () => {
  if (!validateCreate()) return
  createUser()
}

const createUser = async () => {
  createError.value = ''
  createLoading.value = true
  try {
    const payload = {
      username: createUsername.value.trim(),
      email: createEmail.value.trim(),
      password: createPassword.value,
      users_admin: createRole.value === 'Admin',
    }
    await createUserAdmin(payload)
    await fetchUsers()
    showCreate.value = false
    showCreated.value = true
    resetCreateForm()
  } catch (err: unknown) {
    createError.value = getAdminErrorMessage(err, 'Unable to create user.')
  } finally {
    createLoading.value = false
  }
}

const confirmDelete = async () => {
  if (!selectedUser.value) return
  deleteError.value = ''
  deleteLoading.value = true
  try {
    await deleteUserByEmail(selectedUser.value.email)

    users.value = users.value.filter(
      (u) => String(u.id) !== String(selectedUser.value?.id),
    )
    showDelete.value = false
    showDeletedToast.value = true
    selectedUser.value = null
  } catch (err: unknown) {
    deleteError.value = getAdminErrorMessage(err, 'Unable to delete user.')
  } finally {
    deleteLoading.value = false
  }
}

const editValidationError = computed(() => {
  if (!editPassword.value && !editConfirmPassword.value) return ''
  if (editPassword.value.length > 0 && !isPasswordValid(editPassword.value)) {
    return passwordValidationMessage
  }
  if (
    editConfirmPassword.value.length > 0 &&
    editPassword.value !== editConfirmPassword.value
  ) {
    return 'Passwords do not match!'
  }
  return ''
})

const submitEdit = async () => {
  if (!editUser.value) return
  editError.value = ''

  if (editValidationError.value) {
    editError.value = editValidationError.value
    return
  }

  const updates: {
    username?: string
    email?: string
    users_admin?: boolean
  } = {}
  if (
    editUsername.value.trim() &&
    editUsername.value.trim() !== editUser.value.username
  ) {
    updates.username = editUsername.value.trim()
  }
  if (
    editEmail.value.trim() &&
    editEmail.value.trim() !== editUser.value.email
  ) {
    updates.email = editEmail.value.trim()
  }
  const roleValue = editRole.value === 'Admin'
  if (
    (roleValue && editUser.value.role !== 'Admin') ||
    (!roleValue && editUser.value.role !== 'Non-admin')
  ) {
    updates.users_admin = roleValue
  }

  const wantsPasswordReset = Boolean(editPassword.value)
  if (Object.keys(updates).length === 0 && !wantsPasswordReset) {
    editError.value = 'No changes to update.'
    return
  }

  editLoading.value = true
  try {
    if (Object.keys(updates).length > 0) {
      await updateUserByEmail(editUser.value.email, updates)
    }

    if (wantsPasswordReset) {
      const userId = Number(editUser.value.id)
      if (Number.isNaN(userId)) {
        editError.value = 'Unable to reset password.'
        return
      }
      await resetUserPassword(userId, editPassword.value)
    }

    await fetchUsers()
    showEdit.value = false
    editUser.value = null
    showUpdated.value = true
  } catch (err: unknown) {
    editError.value = getAdminErrorMessage(err, 'Unable to update user.')
  } finally {
    editLoading.value = false
  }
}
</script>

<template>
  <AppShell title="Users" subtitle="Manage, create, update, and delete users">
    <UniTablePanel>
      <div class="actions-row">
        <v-btn class="create-btn" @click="openCreate">Create User</v-btn>
      </div>

      <div v-if="loading" class="muted">Loading users...</div>
      <ErrorSnackbar :message="error" />
      <div v-if="isEmpty" class="muted">No users found.</div>

      <div class="users-grid">
        <div v-for="user in users" :key="user.id" class="user-card">
          <button
            class="user-card-main"
            type="button"
            @click="openUser(user)"
            @keydown.enter="openUser(user)"
            @keydown.space.prevent="openUser(user)"
          >
            <div class="user-card-header">
              <div class="user-avatar">
                {{ user.username.slice(0, 1).toUpperCase() }}
              </div>
              <div>
                <p class="user-name">{{ user.username || '-' }}</p>
                <p class="user-email">{{ user.email || '-' }}</p>
              </div>
            </div>
            <div class="user-role">{{ user.role }}</div>
          </button>
          <div class="user-actions">
            <v-btn
              icon
              size="small"
              class="icon-btn edit-icon-btn"
              aria-label="Edit user"
              @click.stop="handleEditClick(user)"
            >
              <v-icon size="18">mdi-pencil</v-icon>
            </v-btn>
            <v-btn
              icon
              size="small"
              class="icon-btn delete-icon-btn"
              aria-label="Delete user"
              @click.stop="handleDeleteClick(user)"
            >
              <v-icon size="18">mdi-trash-can</v-icon>
            </v-btn>
          </div>
        </div>
      </div>
    </UniTablePanel>

    <UniSnackbar v-model="showDeleted" type="success" timeout="2500">
      User deleted successfully
    </UniSnackbar>
    <UniSnackbar v-model="showCreated" type="success" timeout="2500">
      User successfully created
    </UniSnackbar>
    <UniSnackbar v-model="showUpdated" type="success" timeout="2500">
      User updated successfully
    </UniSnackbar>
    <UniSnackbar v-model="showDeletedToast" type="success" timeout="2500">
      User deleted successfully
    </UniSnackbar>

    <v-dialog v-model="showCreate" max-width="520">
      <v-card class="create-card">
        <h3>Create New User</h3>
        <v-text-field
          v-model="createUsername"
          label="Username"
          variant="outlined"
          class="account-input"
        />
        <v-text-field
          v-model="createEmail"
          label="Email"
          type="email"
          variant="outlined"
          class="account-input"
        />
        <v-text-field
          v-model="createPassword"
          label="Password"
          :type="showPassword ? 'text' : 'password'"
          :append-inner-icon="showPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(validationError)"
          class="account-input"
          @click:append-inner="showPassword = !showPassword"
        />
        <v-text-field
          v-model="createConfirmPassword"
          label="Confirm Password"
          :type="showConfirmPassword ? 'text' : 'password'"
          :append-inner-icon="showConfirmPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(validationError)"
          class="account-input"
          @click:append-inner="showConfirmPassword = !showConfirmPassword"
        />
        <ErrorSnackbar :message="validationError || createError" />
        <div class="role-row">
          <v-btn
            variant="outlined"
            :class="{ active: createRole === 'Admin' }"
            @click="createRole = 'Admin'"
          >
            Admin
          </v-btn>
          <v-btn
            variant="outlined"
            :class="{ active: createRole === 'Non-admin' }"
            @click="createRole = 'Non-admin'"
          >
            Non-Admin
          </v-btn>
        </div>
        <v-btn
          class="create-btn"
          :loading="createLoading"
          @click="submitCreate"
        >
          Create User
        </v-btn>
      </v-card>
    </v-dialog>

    <v-dialog v-model="showDelete" max-width="460">
      <v-card class="delete-card">
        <h3>Delete User</h3>
        <p class="delete-copy">Are you sure you want to delete this user?</p>
        <div class="delete-details">
          <p><strong>Username:</strong> {{ selectedUser?.username || '-' }}</p>
          <p><strong>Email:</strong> {{ selectedUser?.email || '-' }}</p>
        </div>
        <ErrorSnackbar :message="deleteError" />
        <div class="delete-actions">
          <v-btn variant="outlined" @click="showDelete = false"> Cancel </v-btn>
          <v-btn
            class="delete-icon-btn"
            :loading="deleteLoading"
            @click="confirmDelete"
          >
            Delete User
          </v-btn>
        </div>
      </v-card>
    </v-dialog>

    <v-dialog v-model="showEdit" max-width="560">
      <v-card class="create-card edit-card">
        <h3>Edit User</h3>
        <v-text-field
          v-model="editUsername"
          label="Username"
          variant="outlined"
          class="account-input"
          autocomplete="off"
        />
        <v-text-field
          v-model="editEmail"
          label="Email"
          type="email"
          variant="outlined"
          class="account-input"
          autocomplete="off"
        />
        <v-text-field
          v-model="editPassword"
          label="New Password"
          :type="showEditPassword ? 'text' : 'password'"
          :append-inner-icon="showEditPassword ? 'mdi-eye-off' : 'mdi-eye'"
          variant="outlined"
          :error="Boolean(editValidationError)"
          class="account-input"
          autocomplete="new-password"
          @click:append-inner="showEditPassword = !showEditPassword"
        />
        <v-text-field
          v-model="editConfirmPassword"
          label="Confirm New Password"
          :type="showEditConfirmPassword ? 'text' : 'password'"
          :append-inner-icon="
            showEditConfirmPassword ? 'mdi-eye-off' : 'mdi-eye'
          "
          variant="outlined"
          :error="Boolean(editValidationError)"
          class="account-input"
          autocomplete="new-password"
          @click:append-inner="
            showEditConfirmPassword = !showEditConfirmPassword
          "
        />
        <ErrorSnackbar :message="editValidationError || editError" />
        <div class="role-row">
          <v-btn
            variant="outlined"
            :class="{ active: editRole === 'Admin' }"
            @click="editRole = 'Admin'"
          >
            Admin
          </v-btn>
          <v-btn
            variant="outlined"
            :class="{ active: editRole === 'Non-admin' }"
            @click="editRole = 'Non-admin'"
          >
            Non-Admin
          </v-btn>
        </div>
        <v-btn class="create-btn" :loading="editLoading" @click="submitEdit">
          Save Changes
        </v-btn>
      </v-card>
    </v-dialog>
  </AppShell>
</template>

<style scoped>

.users-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 1rem;
}

.actions-row {
  display: flex;
  justify-content: flex-start;
  margin-bottom: 1rem;
}

.create-btn {
  background: linear-gradient(135deg, #69b7ee, #1f6da8);
  color: #ffffff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
}

.create-btn:hover {
  background: linear-gradient(135deg, #7ac2f2, #2b7fba);
}

.create-card {
  padding: 1.5rem;
  background: #08243a;
  color: #eef7ff;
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

.user-card {
  display: block;
  background: rgba(7, 31, 52, 0.7);
  border-radius: 14px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  padding: 1rem;
  text-align: left;
  color: inherit;
  cursor: pointer;
  transition:
    transform 0.15s ease,
    box-shadow 0.15s ease;
  text-decoration: none;
  outline: none;
}

.user-card-main {
  width: 100%;
  border: none;
  background: transparent;
  padding: 0;
  text-align: left;
  cursor: pointer;
  color: inherit;
}

.user-card-main:focus-visible {
  box-shadow: 0 0 0 2px rgba(185, 220, 246, 0.65);
  border-radius: 10px;
}

.user-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 16px 30px rgba(8, 6, 16, 0.4);
}

.user-card-header {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  margin-bottom: 0.75rem;
}

.user-avatar {
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: #b9dcf6;
  color: #0f3f70;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.user-name {
  margin: 0;
  font-weight: 700;
  color: #f8fcff;
}

.user-email {
  margin: 0;
  color: rgba(255, 255, 255, 0.6);
  font-size: 0.85rem;
}

.user-role {
  display: inline-flex;
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  background: rgba(57, 133, 190, 0.25);
  font-size: 0.8rem;
  font-weight: 600;
}

.user-actions {
  margin-top: 0.75rem;
  display: flex;
  justify-content: flex-end;
  gap: 0.5rem;
}

.icon-btn {
  border-radius: 10px;
  min-width: 34px;
}

.edit-icon-btn {
  background: linear-gradient(135deg, #69eeb0, #149c58);
  color: #ffffff;
  box-shadow: 0 12px 28px rgba(33, 93, 143, 0.45);
}

.delete-icon-btn {
  background: linear-gradient(135deg, #922626, #6d1616);
  color: #ffffff;
  box-shadow: 0 12px 28px rgba(122, 30, 30, 0.45);
}

.delete-card {
  padding: 1.5rem;
  background: #08243a;
  color: #eef7ff;
  display: grid;
  gap: 0.75rem;
}

.delete-copy {
  margin: 0;
}

.delete-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.delete-details {
  display: grid;
  gap: 0.35rem;
}

.delete-details p {
  margin: 0;
}

.edit-card h3 {
  margin: 0;
}

.edit-card :deep(input:-webkit-autofill),
.edit-card :deep(textarea:-webkit-autofill),
.edit-card :deep(select:-webkit-autofill) {
  box-shadow: 0 0 0px 1000px #08243a inset;
  -webkit-text-fill-color: #eef7ff;
  transition: background-color 9999s ease-out 0s;
}

.muted {
  color: rgba(255, 255, 255, 0.65);
}

@media (max-width: 980px) {
  .admin-panel {
    padding: 1.25rem;
  }
}
</style>
