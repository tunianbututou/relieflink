<template>
  <header class="public-header">
    <div class="page-container header-inner">
      <router-link to="/" class="brand">
        <span class="brand-mark">
          <svg viewBox="0 0 40 40" width="28" height="28" fill="none">
            <path d="M6 26c5-11 23-11 28 0" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" />
            <path d="M5 26h30M11 26v6M20 22v10M29 26v6" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" />
            <path d="M12 13c2-4 7-5 10-2 3-2 8 0 8 4" stroke="#e9783d" stroke-width="2.6" stroke-linecap="round" />
          </svg>
        </span>
        <span class="brand-text">
          <strong>驰援云桥</strong>
          <small>救灾物资协同与透明履约平台</small>
        </span>
      </router-link>

      <nav class="desktop-nav">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          :class="{ active: isActive(item.to) }"
        >
          {{ item.label }}
        </router-link>
      </nav>

      <div class="header-actions">
        <NotificationBell v-if="authState.token" />
        <template v-if="!authState.token">
          <router-link to="/login" class="login-link">登录 / 注册</router-link>
          <router-link to="/login" class="el-button el-button--primary is-round demo-header-btn">演示一键体验</router-link>
        </template>
        <template v-else>
          <el-dropdown trigger="click" @command="handleCommand">
            <div class="user-chip">
              <el-avatar :size="30" :src="(authState.user?.avatar || '').match(/^(\/|https?:|data:)/) ? authState.user?.avatar : undefined">{{ userInitial }}</el-avatar>
              <span class="user-name">{{ authState.user?.name || '用户' }}</span>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>{{ primaryRoleLabel }}</el-dropdown-item>
                <el-dropdown-item divided command="my">我的捐助</el-dropdown-item>
                <el-dropdown-item command="cert">我的荣誉与证书</el-dropdown-item>
                <el-dropdown-item command="switch" divided>切换 / 体验其他身份</el-dropdown-item>
                <el-dropdown-item command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button type="primary" round class="workbench-btn" @click="router.push('/app')">
            <el-icon class="mr-4"><Grid /></el-icon>进入工作台
          </el-button>
        </template>
        <el-button class="mobile-menu-btn" circle @click="mobileOpen = true"><el-icon><Menu /></el-icon></el-button>
      </div>
    </div>

    <el-drawer v-model="mobileOpen" direction="rtl" size="290px" title="驰援云桥导航">
      <div class="mobile-links">
        <router-link v-for="item in navItems" :key="item.to" :to="item.to" @click="mobileOpen = false">{{ item.label }}</router-link>
        <el-divider />
        <template v-if="authState.token">
          <el-button type="primary" class="w-full" @click="router.push('/app'); mobileOpen = false">进入工作台</el-button>
          <el-button class="w-full ml-0" style="margin-left: 0; margin-top: 10px" @click="handleCommand('switch')">切换演示身份</el-button>
        </template>
        <el-button v-else type="primary" class="w-full" @click="router.push('/login'); mobileOpen = false">登录 / 一键体验</el-button>
      </div>
    </el-drawer>
  </header>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { authState, clearAuth, primaryRole } from '../auth'
import { roleLabel } from '../utils/format'

const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)

const navItems = computed(() => {
  const items = [
    { label: '首页 / 热榜', to: '/' },
    { label: '需求大厅', to: '/demands' },
    { label: '物流查询', to: '/track' },
    { label: '公示看板', to: '/transparency' },
    { label: '荣誉与证书', to: '/achievements' },
  ]
  if (authState.token) items.push({ label: '我的捐助', to: '/my/donations' })
  return items
})

const userInitial = computed(() => (authState.user?.name || '爱').slice(0, 1))
const primaryRoleLabel = computed(() => `${roleLabel(primaryRole.value)} · 当前身份`)

function isActive(to: string) {
  if (to === '/') return route.path === '/'
  return route.path === to || route.path.startsWith(`${to}/`)
}

async function handleCommand(cmd: string) {
  if (cmd === 'my') router.push('/my/donations')
  else if (cmd === 'cert') router.push('/app/certificates')
  else if (cmd === 'switch') router.push('/login')
  else if (cmd === 'logout') {
    try {
      await ElMessageBox.confirm('确认退出当前账号？', '退出登录', { type: 'info' })
      clearAuth()
      router.push('/')
    } catch {
      // cancelled
    }
  }
}
</script>

<style scoped>
.public-header {
  position: sticky;
  top: 0;
  z-index: 50;
  height: 74px;
  background: rgba(250, 251, 251, 0.88);
  backdrop-filter: saturate(160%) blur(18px);
  -webkit-backdrop-filter: saturate(160%) blur(18px);
  border-bottom: 1px solid rgba(20, 42, 51, 0.08);
}
.header-inner {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 22px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  flex-shrink: 0;
}
.brand-mark {
  width: 42px;
  height: 42px;
  border-radius: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  background: linear-gradient(140deg, #123c3a, #176b63);
  box-shadow: 0 8px 18px -8px rgba(18, 60, 58, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.25);
}
.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}
.brand-text strong {
  font-size: 20px;
  font-weight: 900;
  letter-spacing: 0.04em;
  color: #123c3a;
}
.brand-text small {
  font-size: 10.5px;
  color: #6b7f86;
  margin-top: 3px;
  letter-spacing: 0.02em;
}
.desktop-nav {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 1;
  justify-content: center;
}
.desktop-nav a {
  padding: 8px 13px;
  border-radius: 999px;
  font-size: 14px;
  font-weight: 600;
  color: #3c535b;
  transition: all 0.2s ease;
  white-space: nowrap;
}
.desktop-nav a:hover {
  color: #176b63;
  background: rgba(23, 107, 99, 0.06);
}
.desktop-nav a.active {
  color: #123c3a;
  background: #e5f2ef;
}
.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
.login-link {
  font-weight: 600;
  color: #176b63;
  font-size: 13px;
  white-space: nowrap;
}
.demo-header-btn {
  font-size: 13px;
  height: 36px;
}
.user-chip {
  display: flex;
  align-items: center;
  gap: 7px;
  cursor: pointer;
  padding: 4px 6px;
  border-radius: 99px;
  border: 1px solid rgba(20, 42, 51, 0.08);
  background: #fff;
}
.user-name {
  max-width: 92px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  font-weight: 600;
}
.workbench-btn {
  font-weight: 700;
  box-shadow: 0 8px 18px -10px rgba(18, 60, 58, 0.6);
}
.mr-4 { margin-right: 4px; }
.mobile-menu-btn {
  display: none;
}
.mobile-links {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.mobile-links a {
  padding: 12px 14px;
  border-radius: 12px;
  font-weight: 600;
  background: #f5f8f8;
}
@media (max-width: 1180px) {
  .desktop-nav {
    display: none;
  }
  .mobile-menu-btn {
    display: inline-flex;
  }
}
@media (max-width: 640px) {
  .brand-text small,
  .user-name,
  .workbench-btn,
  .login-link {
    display: none;
  }
  .header-actions {
    gap: 6px;
  }
}
</style>
