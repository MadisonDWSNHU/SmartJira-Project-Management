<template>
  <v-dialog v-model="showPopup" persistent max-width="440">
    <v-card class="inactivity-modal">
      <div class="clock-badge">
        <svg
          width="38"
          height="38"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
      </div>

      <v-card-title class="modal-title"> Are you still there? </v-card-title>

      <v-card-text class="modal-message">
        <p>
          You’ve been inactive for a while. Stay signed in to continue working.
        </p>

        <p class="session-notice">Your session will end soon.</p>
      </v-card-text>

      <v-card-actions class="modal-actions">
        <v-btn class="logout-button" variant="outlined" @click="logoutNow">
          Log Out
        </v-btn>

        <v-btn class="stay-button" variant="flat" @click="stayLoggedIn">
          Stay Logged In
        </v-btn>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()

const showPopup = ref(false)

let warningTimer: number | null = null
let logoutTimer: number | null = null

const EVENTS = ['click', 'mousemove', 'mousedown', 'scroll', 'keyup']

const clearTimers = () => {
  if (warningTimer) clearTimeout(warningTimer)
  if (logoutTimer) clearTimeout(logoutTimer)
}

const startTimers = () => {
  clearTimers()
  showPopup.value = false
  // popup after 30 min
  warningTimer = window.setTimeout(
    () => {
      if (!auth.isAuthenticated) return
      showPopup.value = true
    },
    30 * 60 * 1000,
  )
  // logout after 60 min
  logoutTimer = window.setTimeout(
    () => {
      if (!auth.isAuthenticated) return
      logoutNow()
    },
    60 * 60 * 1000,
  )
}

const resetTimers = () => {
  if (!auth.isAuthenticated) return
  if (showPopup.value) {
    return
  }
  startTimers()
}

const stayLoggedIn = () => {
  startTimers()
  showPopup.value = false
}

const logoutNow = () => {
  auth.logout()
  showPopup.value = false
}

onMounted(() => {
  EVENTS.forEach((e) => window.addEventListener(e, resetTimers))
  startTimers()
})

onUnmounted(() => {
  EVENTS.forEach((e) => window.removeEventListener(e, resetTimers))
  clearTimers()
})
</script>

<style scoped>
.inactivity-modal {
  padding: 30px 24px 24px;
  border: 2px solid #60a5fa;
  border-radius: 20px !important;
  background: linear-gradient(135deg, #69b7ee, #1f6da8);
  color: #fff;
  text-align: center;
  box-shadow: 0 20px 60px rgb(0 0 0 / 25%) !important;
}

.clock-badge {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 76px;
  height: 76px;
  margin: 0 auto 18px;
  border-radius: 50%;
  background: #9cc6f5;
  color: #1d4ed8;
}

.modal-title {
  padding: 0;
  font-size: 26px;
  font-weight: 700;
  line-height: 1.3;
  white-space: normal;
}

.modal-message {
  padding: 18px 0 28px;
  font-size: 16px;
  font-weight: 700;
  line-height: 1.6;
  color: #fff;
}

.modal-message p {
  margin: 0;
}

.modal-message .session-notice {
  margin-top: 16px;
  font-size: 14px;
}

.modal-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  padding: 0;
}

.modal-actions .v-btn {
  flex: 1 1 150px;
  min-height: 46px;
  margin: 0;
  border-radius: 9px;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: normal;
  text-transform: none;
}

.logout-button {
  border-color: var(--smart-red);
  color: var(--smart-red);
}

.stay-button {
  background: var(--smart-green);
  color: #ffffff;
}
</style>
