<!-- Reusable page layout component: includes the side bar and the main page view. -->
<script setup lang="ts">
import InactivityPopup from '~/components/AutoLogout.vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { navigateTo, useRoute, useState } from '#app'
import { useAuthStore } from '@/stores/auth'
import UniTooltip from '~/components/Universal/Uni-Tooltip-Content.vue'

defineProps<{
  title?: string
  titleIcon?: string
  subtitle?: string
}>()

const route = useRoute()
const auth = useAuthStore()
const sidebarCollapsed = useState<boolean>('sidebar-collapsed', () => false)
const username = computed(() => auth.username?.trim() || 'User')
const userEmail = computed(() => auth.email?.trim() || '')
const userInitial = computed(() => username.value[0].toUpperCase())
const isMenuOpen = ref(false)
const userMenuRef = ref<HTMLElement | null>(null)

const toggleMenu = () => {
  isMenuOpen.value = !isMenuOpen.value
}
const closeMenu = () => {
  isMenuOpen.value = false
}
const goToAccount = () => {
  closeMenu()
  navigateTo('/account')
}
const handleDocumentClick = (event: MouseEvent) => {
  if (!userMenuRef.value) return
  if (!userMenuRef.value.contains(event.target as Node)) {
    closeMenu()
  }
}

onMounted(() => {
  document.addEventListener('click', handleDocumentClick)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', handleDocumentClick)
})

const links = [
  {
    label: 'Home',
    to: '/home-page',
    icon: 'mdi-home-outline',
  },
  {
    label: 'Sync',
    to: '/sync-configs',
    icon: 'mdi-sync',
  },
  {
    label: 'Tasks',
    to: '/tasks',
    icon: 'mdi-format-list-bulleted',
  },
  {
    label: 'Admin',
    to: '/admin/admin-config',
    icon: 'mdi-shield-account-outline',
    adminOnly: true,
  },
  {
    label: 'T Chart',
    to: '/t-minus',
    icon: 'mdi-chart-timeline',
  },
]

const visibleLinks = computed(() =>
  links.filter((link) => !link.adminOnly || auth.isAdmin),
)

const isActive = (path: string) => route.path === path
const logout = () => auth.logout()
</script>

<template>
  <div class="page-shell" :class="{ 'sidebar-collapsed': sidebarCollapsed }">
    <InactivityPopup v-if="auth.isAuthenticated" />

    <aside id="app-sidebar" v-show="!sidebarCollapsed" class="sidebar">
      <div class="sidebar-heading">
        <div class="logo">SmartJira</div>
        <UniTooltip text="Collapse sidebar" location="right">
          <template #activator="{ props: tooltipProps }">
            <v-btn
              v-bind="tooltipProps"
              class="sidebar-toggle"
              icon="mdi-chevron-double-left"
              variant="text"
              size="small"
              aria-label="Collapse sidebar"
              :aria-expanded="!sidebarCollapsed"
              aria-controls="app-sidebar"
              @click="sidebarCollapsed = true"
            />
          </template>
        </UniTooltip>
      </div>

      <div class="nav-section">Discover</div>
      <nav id="primary-navigation" aria-label="Main navigation">
        <button
          v-for="link in visibleLinks"
          :key="link.to"
          class="nav-link"
          :class="{ active: isActive(link.to) }"
          type="button"
          @click="navigateTo(link.to)"
          :aria-label="link.label"
          :aria-current="isActive(link.to) ? 'page' : undefined"
        >
          <v-icon :icon="link.icon" size="18" aria-hidden="true" />
          <span>{{ link.label }}</span>
        </button>
      </nav>

      <div class="sidebar-divider" aria-hidden="true"></div>
      <button
        class="nav-link logout"
        type="button"
        aria-label="Logout"
        @click="logout"
      >
        <v-icon icon="mdi-logout" size="18" aria-hidden="true" />
        <span>Logout</span>
      </button>

      <div class="sidebar-spacer"></div>
    </aside>

    <main class="content">
      <div class="topbar">
        <UniTooltip
          v-if="sidebarCollapsed"
          text="Expand sidebar"
          location="right"
        >
          <template #activator="{ props: tooltipProps }">
            <v-btn
              v-bind="tooltipProps"
              class="sidebar-toggle sidebar-expand"
              icon="mdi-chevron-double-right"
              variant="text"
              size="small"
              aria-label="Expand sidebar"
              :aria-expanded="false"
              aria-controls="app-sidebar"
              @click="sidebarCollapsed = false"
            />
          </template>
        </UniTooltip>
        <div class="welcome">
          Welcome, <span class="welcome-name">{{ username }}</span>
        </div>
        <div ref="userMenuRef" class="user-menu">
          <button
            class="user-avatar"
            type="button"
            aria-label="Open account menu"
            aria-haspopup="menu"
            :aria-expanded="isMenuOpen"
            @click.stop="toggleMenu"
          >
            {{ userInitial }}
          </button>
          <div v-if="isMenuOpen" class="user-dropdown" role="menu">
            <div class="user-dropdown-header">
              <div
                class="user-avatar user-avatar-lg user-avatar-static"
                aria-hidden="true"
              >
                {{ userInitial }}
              </div>
              <div>
                <div class="user-name">{{ username }}</div>
                <div class="user-hint">{{ userEmail || '-' }}</div>
              </div>
            </div>
            <button class="dropdown-item" type="button" @click="goToAccount">
              Manage Account
            </button>
            <div class="dropdown-divider" role="separator"></div>
            <button
              class="dropdown-item dropdown-item-danger"
              type="button"
              @click="logout"
            >
              Logout
            </button>
          </div>
        </div>
      </div>

      <div class="page-content">
        <header
          v-if="title || subtitle || $slots['header-actions']"
          class="page-header"
        >
          <div>
            <h1 v-if="title" class="page-title">
              <v-icon
                v-if="titleIcon"
                :icon="titleIcon"
                class="title-icon"
                aria-hidden="true"
              />
              {{ title }}
            </h1>
            <p v-if="subtitle" class="muted">{{ subtitle }}</p>
          </div>
          <div v-if="$slots['header-actions']" class="header-actions">
            <slot name="header-actions"></slot>
          </div>
        </header>

        <slot></slot>
      </div>
    </main>
  </div>
</template>

<style scoped>
.page-shell {
  --sidebar-width: 240px;
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-height: 100vh;
  background:
    radial-gradient(
      circle at 12% 18%,
      rgba(68, 155, 214, 0.16),
      transparent 30%
    ),
    radial-gradient(
      circle at 82% 8%,
      rgba(43, 119, 181, 0.24),
      transparent 35%
    ),
    linear-gradient(135deg, #071926, #0b2740 40%, #071926 85%);
  color: #eef7ff;
}

.page-shell.sidebar-collapsed {
  grid-template-columns: minmax(0, 1fr);
}

.sidebar-collapsed .content {
  grid-column: 1;
}

.sidebar-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 36px;
  margin-bottom: 0.6rem;
}

.sidebar-toggle {
  flex-shrink: 0;
  color: #a0bfdf;
}

.sidebar-toggle:hover {
  color: #eef7ff;
  background: rgba(77, 157, 214, 0.2);
}

.sidebar-expand {
  margin-right: auto;
}

.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 30;
  width: var(--sidebar-width);
  box-sizing: border-box;
  overflow-y: auto;
  background: linear-gradient(
    180deg,
    rgba(10, 39, 64, 0.9),
    rgba(7, 25, 42, 0.95)
  );
  border-right: 1px solid rgba(255, 255, 255, 0.06);
  padding: 1.5rem 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.sidebar-spacer {
  flex: 1;
}

.logo {
  font-weight: 800;
  color: #eef7ff;
}

.nav-section {
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: rgba(255, 255, 255, 0.55);
  margin-top: 0.6rem;
}

.nav-link {
  width: 100%;
  background: none;
  border: none;
  font: inherit;
  text-align: left;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 0.55rem;
  padding: 0.55rem 0.65rem;
  border-radius: 10px;
  color: rgba(255, 255, 255, 0.82);
  text-decoration: none;
}

.nav-link.active {
  background: rgba(77, 157, 214, 0.2);
  font-weight: 700;
}

.sidebar-divider {
  height: 1px;
  background: rgba(255, 255, 255, 0.08);
  margin: 0.5rem 0;
}

.logout {
  background: none;
  border: none;
  width: 100%;
  text-align: left;
  cursor: pointer;
}

.content {
  grid-column: 2;
  min-width: 0;
  padding: 0;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.85rem;
  min-height: 74px;
  padding: 0 2rem;
  background: rgba(9, 39, 66, 0.88);
  border-bottom: 1px solid rgba(185, 220, 246, 0.16);
  box-shadow: 0 10px 30px rgba(4, 18, 31, 0.28);
  backdrop-filter: blur(12px);
}

.page-content {
  padding: 1.25rem 2rem 2.5rem;
}

.welcome {
  font-weight: 700;
  letter-spacing: 0.01em;
  color: rgba(238, 247, 255, 0.9);
}

.welcome-name {
  color: #f6fbff;
}

.user-avatar {
  width: 36px;
  height: 36px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 0.9rem;
  background: #b9dcf6;
  color: #0f3f70;
  box-shadow: 0 0 0 2px rgba(185, 220, 246, 0.28);
  border: none;
  cursor: pointer;
}

.user-avatar-static {
  cursor: default;
}

.user-menu {
  position: relative;
}

.user-dropdown {
  position: absolute;
  right: 0;
  top: 46px;
  width: 240px;
  background: linear-gradient(
    180deg,
    rgba(9, 39, 66, 0.98),
    rgba(7, 25, 42, 0.98)
  );
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 16px;
  padding: 0.85rem;
  box-shadow: 0 18px 40px rgba(6, 4, 12, 0.55);
  z-index: 30;
}

.user-dropdown-header {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  margin-bottom: 0.65rem;
}

.user-avatar-lg {
  width: 42px;
  height: 42px;
  font-size: 1rem;
  box-shadow: 0 0 0 3px rgba(185, 220, 246, 0.22);
}

.user-name {
  font-weight: 700;
  color: #eef7ff;
}

.user-hint {
  font-size: 0.8rem;
  color: rgba(255, 255, 255, 0.55);
}

.dropdown-item {
  width: 100%;
  padding: 0.6rem 0.75rem;
  border-radius: 10px;
  border: none;
  background: rgba(57, 133, 190, 0.2);
  color: #eef7ff;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
}

.dropdown-item:hover {
  background: rgba(57, 133, 190, 0.32);
}

.dropdown-divider {
  height: 1px;
  background: rgba(255, 255, 255, 0.08);
  margin: 0.6rem 0;
}

.dropdown-item-danger {
  background: rgba(255, 255, 255, 0.06);
  color: rgba(255, 255, 255, 0.85);
}

.dropdown-item-danger:hover {
  background: rgba(255, 255, 255, 0.16);
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  margin-bottom: 1rem;
}

.page-title {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin: 0 0 0.2rem;
  font-family: inherit;
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.2;
  color: #f6fbff;
}

.title-icon {
  font-size: 1em;
  color: #69b7ee;
}

.muted {
  color: rgba(255, 255, 255, 0.7);
  margin: 0;
}

.header-actions {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  gap: 0.6rem;
  max-width: 100%;
}

@media (max-width: 1100px) {
  .page-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .topbar {
    justify-content: space-between;
    padding: 0 1rem;
  }

  .page-content {
    padding: 1rem 1rem 2rem;
  }
}
</style>
