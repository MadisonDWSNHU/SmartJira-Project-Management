import { defineStore } from 'pinia'
import { refreshSession } from '@/services/auth'
import { getMe, getUserByQuery } from '@/services/users'

const storage = {
  get(key: string) {
    return import.meta.client ? localStorage.getItem(key) : null
  },
  set(key: string, value: string) {
    if (import.meta.client) {
      localStorage.setItem(key, value)
    }
  },
  remove(key: string) {
    if (import.meta.client) {
      localStorage.removeItem(key)
    }
  },
}

const normalizeAdminValue = (value: unknown) =>
  value === true || value === 'true' || value === 1 || value === '1'

// One rotation per store, even when several API calls expire together.
const pendingRefreshes = new WeakMap<object, Promise<void>>()

export const useAuthStore = defineStore('auth', {
  state: () => ({
    accessToken: null as string | null,
    sessionValidated: false,
    refreshToken: null as string | null,
    isAdmin: false,
    username: null as string | null,
    email: null as string | null,
    userId: null as number | null,
    selectedTChartProjectId: null as number | null,
  }),

  getters: {
    isAuthenticated: (state) => !!state.accessToken && state.sessionValidated,
  },

  actions: {
    async refreshSession() {
      const pending = pendingRefreshes.get(this)
      if (pending) return pending
      const token = this.refreshToken
      if (!token) {
        this.logout()
        throw new Error('No refresh token available')
      }

      const refresh = (async () => {
        try {
          const data = await refreshSession(token)
          // Do not restore a session after logout or a different login.
          if (this.refreshToken !== token) throw new Error('Session changed')
          this.accessToken = data.access_token
          this.refreshToken = data.refresh_token
          this.persist()
        } catch (error) {
          const status = (error as { response?: { status?: number } }).response
            ?.status
          if (
            this.refreshToken === token &&
            (status === 401 || status === 403)
          ) {
            this.logout()
          }
          throw error
        }
      })()
      pendingRefreshes.set(this, refresh)
      try {
        await refresh
      } finally {
        pendingRefreshes.delete(this)
      }
    },

    setAdminStatus(value: boolean) {
      this.isAdmin = value
      storage.set('users_admin', String(value))
    },

    async refreshProfile() {
      if (!this.accessToken) return false

      try {
        const data = await getMe()
        // A completed request must not repopulate a signed-out session.
        if (!this.accessToken) return false
        this.userId = data.id
        this.username = data.username
        this.email = data.email
        storage.set('user_id', String(data.id))
        storage.set('username', data.username)
        storage.set('email', data.email)
        return true
      } catch {
        return false
      }
    },

    async refreshAdminStatus() {
      if (!this.accessToken) {
        this.setAdminStatus(false)
        return
      }

      if (this.userId === null || this.userId === undefined) {
        await this.refreshProfile()
      }

      if (this.userId === null || this.userId === undefined) {
        this.setAdminStatus(false)
        return
      }

      try {
        const result = await getUserByQuery({
          user_id: Number(this.userId),
        })
        const user = result.find((record) => record.id === this.userId)

        this.setAdminStatus(normalizeAdminValue(user?.users_admin))
      } catch {
        this.setAdminStatus(false)
      }
    },

    persist() {
      if (!this.accessToken) return

      const userId =
        this.userId !== null && this.userId !== undefined
          ? String(this.userId)
          : ''

      storage.set('access_token', this.accessToken)
      storage.set('refresh_token', this.refreshToken ?? '')
      storage.set('users_admin', String(this.isAdmin))
      storage.set('username', this.username ?? '')
      storage.set('email', this.email ?? '')
      storage.set('user_id', userId)
    },

    clearPersisted() {
      storage.remove('access_token')
      storage.remove('refresh_token')
      storage.remove('users_admin')
      storage.remove('username')
      storage.remove('email')
      storage.remove('user_id')
    },

    async startSession(accessToken: string, refreshToken: string) {
      this.accessToken = accessToken
      this.refreshToken = refreshToken
      this.sessionValidated = true
      this.isAdmin = false
      this.username = null
      this.email = null
      this.userId = null
      this.selectedTChartProjectId = null

      storage.set('access_token', accessToken)
      storage.set('refresh_token', refreshToken)
      storage.set('users_admin', 'false')
      storage.remove('username')
      storage.remove('email')
      storage.remove('user_id')

      await this.refreshProfile()
      await this.refreshAdminStatus()
    },

    clearSession() {
      this.accessToken = null
      this.sessionValidated = false
      this.refreshToken = null
      this.isAdmin = false
      this.username = null
      this.email = null
      this.userId = null
      this.selectedTChartProjectId = null
      this.clearPersisted()
    },

    logout() {
      this.clearSession()
      if (import.meta.client) {
        navigateTo('/login')
      }
    },

    async restore() {
      if (!import.meta.client) return

      this.sessionValidated = false
      this.accessToken = storage.get('access_token')
      this.refreshToken = storage.get('refresh_token')
      const storedUsername = storage.get('username')
      this.username =
        storedUsername && storedUsername.length > 0 ? storedUsername : null
      const storedEmail = storage.get('email')
      this.email = storedEmail && storedEmail.length > 0 ? storedEmail : null

      const storedUserId = storage.get('user_id')
      if (storedUserId !== null && storedUserId !== '') {
        const parsedUserId = Number(storedUserId)
        this.userId = Number.isNaN(parsedUserId) ? null : parsedUserId
      } else {
        this.userId = null
      }

      this.isAdmin = false

      if (!this.accessToken && this.refreshToken) {
        try {
          await this.refreshSession()
        } catch {
          // Leave temporary network failures available for a later retry.
        }
      }

      if (this.accessToken) {
        if (!(await this.refreshProfile()) || !this.accessToken) {
          this.clearSession()
          return
        }
        this.sessionValidated = true
        await this.refreshAdminStatus()
      }
    },
  },
})
