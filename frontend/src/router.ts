import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authState } from './auth'

const routes: RouteRecordRaw[] = [
  { path: '/', component: () => import('./views/HomeView.vue'), meta: { title: '首页与热榜' } },
  { path: '/demands', component: () => import('./views/DemandsView.vue'), meta: { title: '需求大厅' } },
  { path: '/demands/:id', component: () => import('./views/DemandDetailView.vue'), meta: { title: '需求详情' } },
  { path: '/track', component: () => import('./views/TrackView.vue'), meta: { title: '物流查询' } },
  { path: '/transparency', component: () => import('./views/TransparencyView.vue'), meta: { title: '公示看板' } },
  { path: '/achievements', component: () => import('./views/AchievementsView.vue'), meta: { title: '荣誉与证书' } },
  { path: '/my/donations', component: () => import('./views/MyDonationsView.vue'), meta: { title: '我的捐助', requiresAuth: true } },
  { path: '/login', component: () => import('./views/LoginView.vue'), meta: { title: '登录与身份体验' } },
  {
    path: '/app',
    component: () => import('./components/AppShell.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'app-overview', component: () => import('./views/app/WorkbenchOverview.vue'), meta: { title: '工作台总览' } },
      { path: 'demands', component: () => import('./views/app/AppDemandsView.vue'), meta: { title: '需求管理', roles: ['demand', 'reviewer', 'admin'] } },
      { path: 'review', component: () => import('./views/app/ReviewCenterView.vue'), meta: { title: '审核与批复中心', roles: ['reviewer', 'admin'] } },
      { path: 'fulfillment', component: () => import('./views/app/FulfillmentView.vue'), meta: { title: '履约漏斗与认领跟催', roles: ['demand', 'admin'] } },
      { path: 'logistics', component: () => import('./views/app/LogisticsView.vue'), meta: { title: '物流调度与异常', roles: ['demand', 'warehouse', 'admin'] } },
      { path: 'warehouse', component: () => import('./views/app/WarehouseDashboardView.vue'), meta: { title: '仓储驾驶舱', roles: ['warehouse', 'admin'] } },
      { path: 'inbound', component: () => import('./views/app/InboundView.vue'), meta: { title: '入库管理', roles: ['warehouse', 'admin'] } },
      { path: 'outbound', component: () => import('./views/app/OutboundView.vue'), meta: { title: '出库管理', roles: ['warehouse', 'admin'] } },
      { path: 'inventory', component: () => import('./views/app/InventoryView.vue'), meta: { title: '库存台账与流水', roles: ['warehouse', 'admin'] } },
      { path: 'stock-ledger', redirect: { path: '/app/inventory', query: { tab: 'ledger' } } },
      { path: 'volunteers', component: () => import('./views/app/VolunteersView.vue'), meta: { title: '志愿者与协作授权', roles: ['volunteer', 'demand', 'admin'] } },
      { path: 'drafts', component: () => import('./views/app/DraftsView.vue'), meta: { title: '非核心协助草稿', roles: ['volunteer'] } },
      { path: 'exports', component: () => import('./views/app/ExportsView.vue'), meta: { title: '报表与导出中心', roles: ['demand', 'reviewer', 'warehouse', 'volunteer', 'admin'] } },
      { path: 'certificates', component: () => import('./views/app/CertificatesView.vue'), meta: { title: '我的成就与证书' } },
      { path: 'users', component: () => import('./views/app/UsersAdminView.vue'), meta: { title: '用户与审计', roles: ['admin'] } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · 驰援云桥` : '驰援云桥 · 救灾物资协同与透明履约平台'
  if (to.matched.some((record) => record.meta.requiresAuth) && !authState.token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  const roleRecords = to.matched.filter((record) => Array.isArray(record.meta.roles))
  if (roleRecords.length) {
    const userRoles = authState.user?.roles || []
    const allowed = roleRecords.every((record) => (record.meta.roles as string[]).some((r) => userRoles.includes(r)))
    if (!allowed) {
      ElMessage.warning('当前身份无权访问该功能，已返回适合您角色的工作台')
      return { path: '/app' }
    }
  }
  return true
})

export default router
