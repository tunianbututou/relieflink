<template>
  <div class="app-shell">
    <aside class="side-nav desktop-side">
      <div class="side-brand" @click="router.push('/')">
        <div class="brand-badge">
          <svg viewBox="0 0 40 40" width="24" height="24" fill="none">
            <path d="M6 26c5-11 23-11 28 0M5 26h30M11 26v6M20 22v10M29 26v6" stroke="currentColor" stroke-width="3" stroke-linecap="round" />
          </svg>
        </div>
        <div>
          <strong>驰援云桥</strong>
          <small>{{ roleLabel(primaryRole) }}工作台</small>
        </div>
      </div>

      <div class="role-card">
        <div class="role-avatar">{{ (authState.user?.name || '用').slice(0, 1) }}</div>
        <div class="min-w-0">
          <div class="role-user">{{ authState.user?.name }}</div>
          <div class="role-tags">{{ roleLabel(primaryRole) }}</div>
        </div>
        <el-tag v-if="authState.user?.verified" size="small" type="success" effect="dark" round>已核验</el-tag>
      </div>

      <div class="menu-scroll">
        <template v-for="(group, gIdx) in menuGroups" :key="gIdx">
          <div v-if="group.label" class="menu-group-label">{{ group.label }}</div>
          <router-link v-for="item in group.items" :key="item.path" :to="item.path" class="menu-item" :class="{ active: isMenuActive(item.path) }">
            <el-icon :size="18"><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </router-link>
        </template>
      </div>

      <div class="side-boundary">
        <div class="flex-center gap-6"><el-icon><Lock /></el-icon><strong>权限边界守护</strong></div>
        <p>{{ boundaryText }}</p>
        <div class="back-portal" @click="router.push('/')">
          <el-icon><Monitor /></el-icon>返回公众门户
        </div>
      </div>
    </aside>

    <el-drawer v-model="mobileMenu" direction="ltr" size="280px" :with-header="false" class="mobile-side-drawer">
      <div class="mobile-menu-inner">
        <div class="side-brand mobile-brand">
          <div class="brand-badge"><el-icon :size="24"><Connection /></el-icon></div>
          <div><strong>驰援云桥</strong><small>{{ roleLabel(primaryRole) }}工作台</small></div>
        </div>
        <router-link v-for="item in flatMenus" :key="item.path" :to="item.path" class="menu-item" :class="{ active: isMenuActive(item.path) }" @click="mobileMenu = false">
          <el-icon :size="18"><component :is="item.icon" /></el-icon><span>{{ item.title }}</span>
        </router-link>
        <el-button class="w-full mt-16" @click="router.push('/'); mobileMenu = false">返回公众门户</el-button>
      </div>
    </el-drawer>

    <div class="app-main">
      <header class="app-topbar">
        <div class="flex-center gap-12">
          <el-button class="mobile-trigger" circle @click="mobileMenu = true"><el-icon><Menu /></el-icon></el-button>
          <div>
            <div class="top-breadcrumb">协同履约工作台 <span>/</span> <strong>{{ route.meta.title || '工作台' }}</strong></div>
            <div class="top-sub">{{ todayText }} · 工具免费 · 权责清晰 · 数据可溯</div>
          </div>
        </div>
        <div class="top-actions">
          <el-button v-if="primaryRole === 'donor'" type="primary" plain round @click="router.push('/my/donations')">我的捐助</el-button>
          <el-button v-else round plain @click="router.push('/demands')"><el-icon class="mr-4"><FirstAidKit /></el-icon>需求大厅</el-button>
          <NotificationBell />
          <el-dropdown trigger="click" @command="onCommand">
            <div class="top-user">
              <el-avatar :size="34" :src="(authState.user?.avatar || '').match(/^(\/|https?:|data:)/) ? authState.user?.avatar : undefined">{{ (authState.user?.name || '用').slice(0, 1) }}</el-avatar>
              <div class="top-user-text">
                <strong>{{ authState.user?.name }}</strong>
                <small>{{ authState.user?.org_name || roleLabel(primaryRole) }}</small>
              </div>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="portal">返回公众首页</el-dropdown-item>
                <el-dropdown-item command="donations">我的捐助</el-dropdown-item>
                <el-dropdown-item command="switch" divided>切换演示身份</el-dropdown-item>
                <el-dropdown-item command="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="app-content">
        <router-view />
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import {
  Odometer,
  DocumentChecked,
  FirstAidKit,
  Filter,
  Van,
  OfficeBuilding,
  Download,
  Box,
  Upload,
  ShoppingCart,
  Avatar,
  EditPen,
  Medal,
  UserFilled,
  DataAnalysis,
  Lock,
} from '@element-plus/icons-vue'
import { authState, clearAuth, primaryRole } from '../auth'
import { roleLabel } from '../utils/format'
import NotificationBell from './NotificationBell.vue'

const route = useRoute()
const router = useRouter()
const mobileMenu = ref(false)

const iconMap: Record<string, any> = {
  Odometer,
  DocumentChecked,
  FirstAidKit,
  Filter,
  Van,
  OfficeBuilding,
  Download,
  Box,
  Upload,
  ShoppingCart,
  Avatar,
  EditPen,
  Medal,
  UserFilled,
  DataAnalysis,
}

function m(path: string, title: string, icon: string) {
  return { path, title, icon: iconMap[icon] }
}

const menuGroups = computed(() => {
  const r = primaryRole.value
  if (r === 'donor') {
    return [
      { label: '公众个人空间', items: [m('/app', '我的总览', 'Odometer'), m('/app/certificates', '我的成就与证书', 'Medal')] },
    ]
  }
  if (r === 'demand') {
    return [
      { label: '需求与履约', items: [m('/app', '工作台总览', 'Odometer'), m('/app/demands', '我的需求', 'FirstAidKit'), m('/app/fulfillment', '履约漏斗与认领跟催', 'Filter'), m('/app/logistics', '物流跟踪', 'Van')] },
      { label: '协同与公示', items: [m('/app/volunteers', '志愿协作审批', 'Avatar'), m('/app/exports', '统计与导出', 'Download'), m('/app/certificates', '我的成就与证书', 'Medal')] },
    ]
  }
  if (r === 'reviewer') {
    return [
      { label: '审核工作空间', items: [m('/app', '工作台总览', 'Odometer'), m('/app/review', '审核与批复中心', 'DocumentChecked'), m('/app/demands', '需求管理', 'FirstAidKit'), m('/app/exports', '统计与导出', 'Download'), m('/app/certificates', '我的成就与证书', 'Medal')] },
    ]
  }
  if (r === 'warehouse') {
    return [
      { label: '仓储运营', items: [m('/app', '工作台总览', 'Odometer'), m('/app/warehouse', '仓储驾驶舱', 'OfficeBuilding'), m('/app/inbound', '入库管理', 'Upload'), m('/app/outbound', '出库管理', 'ShoppingCart'), m('/app/inventory', '库存台账与流水', 'Box'), m('/app/logistics', '物流跟踪', 'Van')] },
      { label: '报表与个人', items: [m('/app/exports', '统计与导出', 'Download'), m('/app/certificates', '我的成就与证书', 'Medal')] },
    ]
  }
  if (r === 'volunteer') {
    return [
      { label: '志愿协作空间', items: [m('/app', '工作台总览', 'Odometer'), m('/app/volunteers', '我的志愿协作', 'Avatar'), m('/app/drafts', '非核心协助草稿', 'EditPen'), m('/app/exports', '协作记录导出', 'DataAnalysis'), m('/app/certificates', '我的成就与证书', 'Medal')] },
    ]
  }
  return [
    { label: '总览与审核', items: [m('/app', '工作台总览', 'Odometer'), m('/app/review', '审核与批复中心', 'DocumentChecked'), m('/app/demands', '需求管理', 'FirstAidKit'), m('/app/fulfillment', '履约漏斗与跟催', 'Filter')] },
    { label: '履约与仓储', items: [m('/app/logistics', '物流调度与异常', 'Van'), m('/app/warehouse', '仓储驾驶舱', 'OfficeBuilding'), m('/app/inbound', '入库管理', 'Upload'), m('/app/outbound', '出库管理', 'ShoppingCart'), m('/app/inventory', '库存台账与流水', 'Box')] },
    { label: '治理与公示', items: [m('/app/volunteers', '志愿者与协作授权', 'Avatar'), m('/app/exports', '统计与导出', 'Download'), m('/app/users', '用户与审计', 'UserFilled'), m('/app/certificates', '我的成就与证书', 'Medal')] },
  ]
})

const flatMenus = computed(() => menuGroups.value.flatMap((g) => g.items))

const boundaryText = computed(() => {
  const map: Record<string, string> = {
    donor: '公众与捐赠方身份仅展示个人捐助与荣誉信息，不开放后台管理菜单。',
    demand: '可管理本机构需求、跟催认领并审批需求协作岗位；无仓储过账与平台审核权限。',
    reviewer: '负责需求初审与批复，物资数量与状态变更全程留痕；无仓库过账权限。',
    warehouse: '负责到货清点、库存预占、出入库确认，确认动作仅限指定责任人。',
    volunteer: '仅在岗位包白名单内协助，不可初审、批复或执行库存最终过账。',
    admin: '拥有全链路平台治理权限，关键审核、授权核验与审计记录可追溯。',
  }
  return map[primaryRole.value] || ''
})

const todayText = new Date().toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric', weekday: 'long' })

function isMenuActive(path: string) {
  if (path === '/app') return route.path === '/app'
  return route.path === path || route.path.startsWith(`${path}/`)
}

async function onCommand(cmd: string) {
  if (cmd === 'portal') router.push('/')
  else if (cmd === 'donations') router.push('/my/donations')
  else if (cmd === 'switch') router.push('/login')
  else if (cmd === 'logout') {
    try {
      await ElMessageBox.confirm('确认退出当前工作台账号？', '退出登录', { type: 'info' })
      clearAuth()
      router.push('/')
    } catch {
      // cancelled
    }
  }
}
</script>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: #f2f5f6;
}
.side-nav {
  width: 248px;
  flex-shrink: 0;
  background:
    radial-gradient(circle at 0% 0%, rgba(33, 135, 124, 0.2), transparent 32%),
    linear-gradient(180deg, #142a33 0%, #10242c 100%);
  color: rgba(255, 255, 255, 0.84);
  display: flex;
  flex-direction: column;
  position: sticky;
  top: 0;
  height: 100vh;
}
.side-brand {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 22px 22px 18px;
  cursor: pointer;
}
.brand-badge {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: linear-gradient(140deg, #176b63, #239488);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 20px -8px rgba(33, 135, 124, 0.7);
}
.side-brand strong {
  display: block;
  font-size: 19px;
  font-weight: 900;
  color: #fff;
  letter-spacing: 0.06em;
}
.side-brand small {
  display: block;
  font-size: 11px;
  color: rgba(255, 255, 255, 0.54);
  margin-top: 2px;
}
.role-card {
  margin: 0 14px 16px;
  padding: 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  align-items: center;
  gap: 10px;
}
.role-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: rgba(233, 120, 61, 0.22);
  color: #ffb48c;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.role-user {
  color: #fff;
  font-weight: 700;
  font-size: 13px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.role-tags {
  color: rgba(255, 255, 255, 0.55);
  font-size: 11px;
}
.menu-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 0 12px 16px;
}
.menu-group-label {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.36);
  padding: 14px 12px 6px;
  letter-spacing: 0.1em;
}
.menu-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 11px 14px;
  margin: 3px 0;
  border-radius: 12px;
  color: rgba(255, 255, 255, 0.74);
  font-size: 13.5px;
  font-weight: 600;
  transition: all 0.18s ease;
}
.menu-item:hover {
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
}
.menu-item.active {
  background: linear-gradient(90deg, rgba(33, 135, 124, 0.42), rgba(23, 107, 99, 0.22));
  color: #fff;
  box-shadow: inset 3px 0 0 #e9783d, 0 4px 14px -8px rgba(0, 0, 0, 0.4);
}
.side-boundary {
  margin: 10px 14px 16px;
  padding: 12px;
  border-radius: 14px;
  background: rgba(0, 0, 0, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.07);
  font-size: 11.5px;
}
.side-boundary strong {
  color: #fff;
  font-size: 12px;
}
.side-boundary p {
  margin: 7px 0 10px;
  color: rgba(255, 255, 255, 0.56);
  line-height: 1.55;
}
.back-portal {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 8px;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.09);
  color: #fff;
  cursor: pointer;
  font-weight: 600;
}
.back-portal:hover {
  background: rgba(255, 255, 255, 0.16);
}
.app-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.app-topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  height: 72px;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(16px);
  border-bottom: 1px solid rgba(20, 42, 51, 0.08);
  padding: 0 26px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.top-breadcrumb {
  font-size: 13px;
  color: #687b82;
}
.top-breadcrumb span {
  margin: 0 6px;
  color: #b2bec2;
}
.top-breadcrumb strong {
  color: #142a33;
  font-size: 15px;
}
.top-sub {
  font-size: 11px;
  color: #8b999f;
  margin-top: 2px;
}
.top-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.top-user {
  display: flex;
  align-items: center;
  gap: 9px;
  cursor: pointer;
  padding-left: 4px;
}
.top-user-text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}
.top-user-text strong {
  font-size: 13px;
}
.top-user-text small {
  font-size: 11px;
  color: #7a8b91;
  max-width: 140px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.app-content {
  padding: 26px;
  max-width: 1640px;
  width: 100%;
  margin: 0 auto;
}
.mobile-trigger {
  display: none;
}
.mobile-menu-inner .menu-item {
  color: #29444d;
}
.mobile-menu-inner .menu-item.active {
  color: #123c3a;
  background: #e7f4f0;
}
.min-w-0 { min-width: 0; }
.gap-6 { gap: 6px; }
.mr-4 { margin-right: 4px; }

@media (max-width: 1024px) {
  .desktop-side {
    display: none;
  }
  .mobile-trigger {
    display: inline-flex;
  }
  .app-content {
    padding: 18px 14px;
  }
  .top-sub,
  .top-user-text {
    display: none;
  }
}
</style>
