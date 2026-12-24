<template>
  <div>
    <!-- 捐赠方专属个人总览：绝不渲染任何仓库、审核、权限管理入口 -->
    <template v-if="primaryRole === 'donor'">
      <section class="wb-hero donor-hero">
        <div>
          <span class="hero-pill">{{ roleLabel(primaryRole) }} · 个人空间</span>
          <h1>{{ authState.user?.name }}，感谢您的善意</h1>
          <p>公众门户与工作台个人空间均不展示后台管理菜单。认领只是意向，填写运单并发货才会推动物资真正出发。</p>
          <div class="hero-tags"><span>工具免费</span><span>认领≠已捐</span><span>签收后发证书</span></div>
        </div>
        <div class="hero-cta-col">
          <el-button type="primary" size="large" class="btn-orange" round @click="router.push('/demands')">去需求大厅认领</el-button>
          <el-button size="large" round class="glass-btn" @click="router.push('/my/donations')">管理我的捐助</el-button>
        </div>
      </section>

      <div class="kpi-grid mt-20">
        <div class="stat-card accent-orange"><div class="stat-card-top"><span class="stat-label">待填运单</span><span class="stat-icon orange"><Timer /></span></div><div class="stat-value num text-orange">{{ donorCounts.pending }}<small>笔</small></div><div class="stat-foot">倒计时内完成填单</div></div>
        <div class="stat-card"><div class="stat-card-top"><span class="stat-label">在途运输</span><span class="stat-icon blue"><Van /></span></div><div class="stat-value num" style="color:#2d6da3">{{ donorCounts.shipped }}<small>笔</small></div><div class="stat-foot">已有真实物流运单</div></div>
        <div class="stat-card accent-dark"><div class="stat-card-top"><span class="stat-label">已到货签收</span><span class="stat-icon"><CircleCheckFilled /></span></div><div class="stat-value num">{{ donorCounts.received }}<small>笔</small></div><div class="stat-foot">真实履约已达成</div></div>
        <div class="stat-card"><div class="stat-card-top"><span class="stat-label">公益积分</span><span class="stat-icon purple"><Medal /></span></div><div class="stat-value num">{{ authState.user?.points || 0 }}<small>分</small></div><div class="stat-foot">信用分 {{ authState.user?.credit_score || 100 }}</div></div>
      </div>

      <div class="grid-2 mt-20 donor-panels">
        <div class="panel">
          <div class="flex-between mb-16"><h3 class="m-0">需要您处理的捐助</h3><el-button link type="primary" @click="router.push('/my/donations')">查看全部</el-button></div>
          <div v-if="pendingClaims.length" class="todo-list">
            <div v-for="c in pendingClaims.slice(0, 5)" :key="c.id" class="todo-row">
              <div><strong>{{ c.demand_title }}</strong><p>截止 {{ fmtTime(c.expires_at) }}</p></div>
              <el-button type="primary" size="small" class="btn-orange" @click="shipClaim = c; shipVisible = true">填运单</el-button>
            </div>
          </div>
          <el-empty v-else description="没有待填运单的捐助，去挑一项急需物资吧" :image-size="72" />
        </div>
        <div class="panel">
          <h3 class="m-0 mb-16">公众快捷服务</h3>
          <div class="quick-tiles">
            <button v-for="q in donorQuick" :key="q.path" type="button" @click="router.push(q.path)"><el-icon :size="22"><component :is="q.icon" /></el-icon><span>{{ q.label }}</span></button>
          </div>
        </div>
      </div>
      <ShipDialog v-model="shipVisible" :claim="shipClaim" @success="loadDonor" />
    </template>

    <!-- 履约与管理工作台总览 -->
    <template v-else>
      <section class="wb-hero">
        <div>
          <div class="flex-center gap-8 flex-wrap">
            <span class="hero-pill">{{ roleLabel(primaryRole) }}视角</span>
            <span v-if="authState.user?.org_name" class="hero-pill subtle">{{ authState.user.org_name }}</span>
          </div>
          <h1>{{ roleGreeting.title }}</h1>
          <p>{{ roleGreeting.desc }}</p>
          <div class="hero-tags"><span>工具免费</span><span>权责清晰</span><span>数据可溯</span></div>
        </div>
        <div class="hero-cta-col">
          <el-button v-if="canCreateDemand" type="primary" size="large" class="btn-orange" round @click="createDemandVisible = true"><el-icon class="mr-4"><Plus /></el-icon>发布新需求</el-button>
          <el-button size="large" round class="glass-btn" @click="router.push('/demands')">查看公众需求大厅</el-button>
        </div>
      </section>

      <div v-if="overview.alerts?.length && hasRole('admin', 'warehouse', 'demand')" class="notice-strip warning mt-20">
        <el-icon color="#e9783d" size="18" class="shrink-0"><WarningFilled /></el-icon>
        <div><strong>当前有 {{ overview.alerts.length }} 条履约预警</strong>，最新提醒：{{ overview.alerts[0].title }} — {{ overview.alerts[0].detail }}</div>
      </div>

      <div class="kpi-grid mt-20">
        <div v-for="(k, idx) in roleKpis" :key="idx" class="stat-card" :class="k.accent" @click="k.to && router.push(k.to)" :style="{ cursor: k.to ? 'pointer' : 'default' }">
          <div class="stat-card-top"><span class="stat-label">{{ k.label }}</span><span class="stat-icon" :class="k.iconClass"><el-icon><component :is="k.icon" /></el-icon></span></div>
          <div class="stat-value num" :style="(k as any).smallValue ? 'font-size:26px' : ''">{{ k.value }}<small v-if="k.unit">{{ k.unit }}</small><template v-if="false">{{ (k as any).smallValue }}</template></div>
          <div class="stat-foot"><span>{{ k.foot }}</span></div>
        </div>
      </div>

      <div v-if="!isVolunteerView" class="charts-row mt-20">
        <div class="panel">
          <div class="flex-between mb-12"><h3 class="m-0">近阶段履约趋势</h3><span class="pill pill-green">实物与意向分离</span></div>
          <EChart :option="trendOption" height="280" />
        </div>
        <div class="panel">
          <div class="flex-between mb-12"><h3 class="m-0">认领转化漏斗</h3><el-button v-if="canSeeFulfillment" link type="primary" @click="router.push('/app/fulfillment')">认领跟催<el-icon><ArrowRight /></el-icon></el-button></div>
          <EChart :option="funnelOption" height="280" />
        </div>
      </div>

      <div v-else class="panel mt-20 volunteer-role-panel">
        <div class="volunteer-illustration"><el-icon :size="34"><Avatar /></el-icon></div>
        <div class="flex-1">
          <h3 class="m-0">志愿者核心权限隔离说明</h3>
          <p>您可在授权岗位包白名单内协助代报需求草稿、整理信息和协助到货清点；<strong>不能初审、不能批复、不能执行入库或出库最终过账</strong>。工时由需求方或管理员确认后计入档案。</p>
        </div>
        <el-button type="primary" round @click="router.push('/app/drafts')">创建协助草稿</el-button>
      </div>

      <div class="grid-2 mt-20 workbench-bottom">
        <div class="panel">
          <div class="flex-between mb-16"><h3 class="m-0">角色快捷入口</h3><span class="text-muted fs-12">按当前身份过滤</span></div>
          <div class="quick-entry-grid">
            <div v-for="q in quickEntries" :key="q.path" class="quick-entry" @click="router.push(q.path)">
              <span class="qe-icon"><el-icon :size="20"><component :is="q.icon" /></el-icon></span>
              <div><strong>{{ q.title }}</strong><p>{{ q.desc }}</p></div>
              <el-icon class="qe-arrow"><ArrowRight /></el-icon>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="flex-between mb-16"><h3 class="m-0">今日待办与关注事项</h3><span class="pill pill-orange">{{ todoItems.length }} 项提示</span></div>
          <div v-if="todoItems.length" class="todo-list">
            <div v-for="(t, i) in todoItems" :key="i" class="todo-row">
              <span class="todo-badge" :class="t.level">{{ t.tag }}</span>
              <div class="flex-1 min-w-0"><strong>{{ t.title }}</strong><p>{{ t.desc }}</p></div>
              <el-button size="small" type="primary" plain @click="router.push(t.to)">{{ t.btn || '去处理' }}</el-button>
            </div>
          </div>
          <el-empty v-else description="当前没有紧急待办，工作运转良好" :image-size="72" />
        </div>
      </div>

      <DemandFormDrawer v-model="createDemandVisible" @success="loadAll" />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { FirstAidKit, Filter, Van, DocumentChecked, OfficeBuilding, Box, Upload, ShoppingCart, Avatar, Download, Medal, DataAnalysis, EditPen, Odometer } from '@element-plus/icons-vue'
import { http } from '../../api'
import { authState, hasRole, primaryRole } from '../../auth'
import { fmtNum, fmtRate, fmtTime, roleLabel, statusLabel } from '../../utils/format'
import EChart from '../../components/EChart.vue'
import ShipDialog from '../../components/ShipDialog.vue'
import DemandFormDrawer from '../../components/DemandFormDrawer.vue'

const router = useRouter()
const overview = ref<any>({})
const demands = ref<any[]>([])
const inbound = ref<any[]>([])
const outbound = ref<any[]>([])
const tasks = ref<any[]>([])
const volunteers = ref<any[]>([])
const claims = ref<any[]>([])
const achievements = ref<any>({})
const createDemandVisible = ref(false)
const shipVisible = ref(false)
const shipClaim = ref<any>(null)

const roleGreetingMap: Record<string, { title: string; desc: string }> = {
  demand: { title: '需求方履约工作台', desc: '掌握认领意向与真实到货之间的差距，及时跟催待发货认领，统筹调配每一笔救援物资。' },
  reviewer: { title: '审核与批复工作台', desc: '初审核验信息真实性，批复明确可执行物资数量。每次通过、退回、驳回均完整留痕。' },
  warehouse: { title: '仓储协同工作台', desc: '从到货预报、责任人清点过账到库存预占、出库签收，让仓库每一件物资来去清晰。' },
  volunteer: { title: '志愿协作工作台', desc: '在官方核验与岗位包授权范围内贡献力量，协助信息透明流动，不越权触碰核心业务审批。' },
  admin: { title: '平台治理总览', desc: '统筹审核、履约、仓储、志愿授权与数据公示，平台权限治理与审计追踪一站掌握。' },
}
const roleGreeting = computed(() => roleGreetingMap[primaryRole.value] || roleGreetingMap.demand)
const canCreateDemand = computed(() => hasRole('demand', 'admin'))
const canSeeFulfillment = computed(() => hasRole('demand', 'admin'))
const isVolunteerView = computed(() => primaryRole.value === 'volunteer')

const donorCounts = computed(() => ({
  pending: claims.value.filter((c) => c.status === 'PENDING_SHIPMENT').length,
  shipped: claims.value.filter((c) => c.status === 'SHIPPED').length,
  received: claims.value.filter((c) => c.status === 'RECEIVED').length,
}))
const pendingClaims = computed(() => claims.value.filter((c) => c.status === 'PENDING_SHIPMENT'))
const donorQuick = [
  { label: '需求大厅', path: '/demands', icon: FirstAidKit },
  { label: '我的捐助', path: '/my/donations', icon: Van },
  { label: '物流查询', path: '/track', icon: Odometer },
  { label: '荣誉查验', path: '/achievements', icon: Medal },
]

const counts = computed(() => ({
  pendingReview: demands.value.filter((d) => d.status === 'PENDING_REVIEW').length,
  pendingApproval: demands.value.filter((d) => d.status === 'PENDING_APPROVAL').length,
  returned: demands.value.filter((d) => d.status === 'RETURNED').length,
  inboundPending: inbound.value.filter((i) => i.status === 'PENDING_CONFIRM').length,
  outboundPending: outbound.value.filter((o) => o.status === 'PENDING_CONFIRM').length,
  activeTasks: tasks.value.filter((t) => t.effective_status === 'ACTIVE').length,
  pendingTasks: tasks.value.filter((t) => t.effective_status === 'PENDING').length,
  officialPending: volunteers.value.filter((v) => v.official_status === 'PENDING_OFFICIAL').length,
}))

const myOfficialProfile = computed(() => volunteers.value.find((v) => String(v.user_id) === String(authState.user?.id)) || (isVolunteerView.value && volunteers.value.length === 1 ? volunteers.value[0] : null))

const roleKpis = computed(() => {
  const cards = overview.value.cards || {}
  const r = primaryRole.value
  if (r === 'demand') {
    return [
      { label: '募集 / 履约中需求', value: cards.active_demands ?? demands.value.filter((d) => d.status === 'PUBLISHED').length, unit: '项', foot: '本机构及公开履约需求', icon: FirstAidKit, to: '/app/demands' },
      { label: '待发货认领人数', value: overview.value.funnel?.unshipped_people ?? 0, unit: '人', foot: '意向占用，需重点跟催', icon: Filter, iconClass: 'orange', accent: 'accent-orange', to: '/app/fulfillment' },
      { label: '当前在途物资', value: fmtNum(cards.in_transit_qty), unit: '件', foot: '已发运未签收（含异常件）', icon: Van, iconClass: 'blue', to: '/app/logistics' },
      { label: '实物到位率', value: fmtRate(cards.fulfillment_rate), unit: '', foot: '仅按已签收实物计算', icon: Medal, accent: 'accent-dark', to: '/app/fulfillment' },
    ]
  }
  if (r === 'reviewer') {
    return [
      { label: '待初审需求', value: counts.value.pendingReview, unit: '项', foot: '核验信息真实性与完整性', icon: DocumentChecked, iconClass: 'orange', accent: 'accent-orange', to: '/app/review' },
      { label: '待批复需求', value: counts.value.pendingApproval, unit: '项', foot: '确定批复数量与上架条件', icon: DocumentChecked, to: '/app/review' },
      { label: '退回补正', value: counts.value.returned, unit: '项', foot: '等待需求方补充材料', icon: EditPen, iconClass: 'blue', to: '/app/demands' },
      { label: '募集 / 履约中', value: cards.active_demands ?? 0, unit: '项', foot: '已上架公开募集需求', icon: FirstAidKit, accent: 'accent-dark', to: '/app/demands' },
    ]
  }
  if (r === 'warehouse') {
    return [
      { label: '全库账面结存', value: fmtNum(cards.current_stock), unit: '件', foot: '含期初储备与已预占库存', icon: Box, to: '/app/inventory' },
      { label: '待确认入库单', value: counts.value.inboundPending, unit: '单', foot: '仅责任人可确认过账', icon: Upload, iconClass: 'orange', accent: 'accent-orange', to: '/app/inbound' },
      { label: '已预占待出库', value: counts.value.outboundPending, unit: '单', foot: '确认后扣减库存并发运', icon: ShoppingCart, iconClass: 'blue', to: '/app/outbound' },
      { label: '运输在途物资', value: fmtNum(cards.in_transit_qty), unit: '件', foot: '预计陆续到仓', icon: Van, accent: 'accent-dark', to: '/app/logistics' },
    ]
  }
  if (r === 'volunteer') {
    return [
      { label: '我的协作任务', value: tasks.value.length, unit: '项', foot: '含申请中及历史任务', icon: Avatar, to: '/app/volunteers' },
      { label: '生效中岗位授权', value: counts.value.activeTasks, unit: '项', foot: `${counts.value.pendingTasks} 项待审批`, icon: Medal, iconClass: 'blue', to: '/app/volunteers' },
      { label: '累计确认工时', value: achievements.value.volunteer_hours ?? authState.user?.volunteer_hours ?? 0, unit: '小时', foot: '需需求方或管理员确认', icon: Odometer, accent: 'accent-dark' },
      { label: '官方线下授权状态', value: myOfficialProfile.value ? (myOfficialProfile.value.official_status === 'VERIFIED' ? '已核验' : myOfficialProfile.value.official_status === 'REVOKED' ? '已撤销' : '待核验') : '未申请', unit: '', smallValue: true, foot: '官方授权是深度协作基础', icon: DocumentChecked, iconClass: 'orange', to: '/app/volunteers' },
    ]
  }
  return [
    { label: '履约中需求', value: cards.active_demands ?? 0, unit: '项', foot: `发布事件 ${cards.published_events || 0} 场`, icon: FirstAidKit, to: '/app/demands' },
    { label: '实物签收到位率', value: fmtRate(cards.fulfillment_rate), unit: '', foot: `已签收 ${fmtNum(cards.received_qty)}`, icon: Medal, accent: 'accent-dark', to: '/app/transparency' },
    { label: '活跃志愿协作', value: cards.volunteers_active ?? 0, unit: '人', foot: `累计工时 ${fmtNum(cards.volunteer_hours)}`, icon: Avatar, iconClass: 'blue', to: '/app/volunteers' },
    { label: '超时释放意向', value: cards.expired_claims ?? 0, unit: '单', foot: '已释放且不计为已捐', icon: Filter, iconClass: 'orange', accent: 'accent-orange', to: '/app/fulfillment' },
  ]
})

const quickEntries = computed(() => {
  const r = primaryRole.value
  const map: Record<string, any[]> = {
    demand: [
      { path: '/app/demands', title: '我的需求管理', desc: '发布、代报确认、变更与下架', icon: FirstAidKit },
      { path: '/app/fulfillment', title: '履约漏斗与跟催', desc: '认领转化、超时提醒与超募分析', icon: Filter },
      { path: '/app/logistics', title: '物流跟踪', desc: '运单轨迹节点与异常处置', icon: Van },
      { path: '/app/volunteers', title: '志愿协作审批', desc: '审批岗位申请并确认工时', icon: Avatar },
    ],
    reviewer: [
      { path: '/app/review', title: '审核与批复中心', desc: '初审与批复分 Tab 处理', icon: DocumentChecked },
      { path: '/app/demands', title: '需求管理', desc: '查看全量需求与状态记录', icon: FirstAidKit },
      { path: '/app/exports', title: '统计与导出', desc: 'Excel / CSV / PDF 报表导出', icon: Download },
      { path: '/app/certificates', title: '我的成就与证书', desc: '积分、徽章与证书存证', icon: Medal },
    ],
    warehouse: [
      { path: '/app/warehouse', title: '仓储驾驶舱', desc: '仓库容量与库存结构一览', icon: OfficeBuilding },
      { path: '/app/inbound', title: '入库管理', desc: '到货预报、清点与责任人过账', icon: Upload },
      { path: '/app/outbound', title: '出库管理', desc: '库存预占、确认出库与签收', icon: ShoppingCart },
      { path: '/app/inventory', title: '库存台账', desc: '批次、效期、预占与流水', icon: Box },
    ],
    volunteer: [
      { path: '/app/volunteers', title: '我的志愿协作', desc: '授权核验、岗位包申请与工时', icon: Avatar },
      { path: '/app/drafts', title: '非核心协助草稿', desc: '代报需求与到货清点草稿', icon: EditPen },
      { path: '/app/exports', title: '协作记录导出', desc: '导出志愿台账与需求公开报表', icon: DataAnalysis },
      { path: '/app/certificates', title: '我的成就与证书', desc: '查看工时、徽章与公益积分', icon: Medal },
    ],
    admin: [
      { path: '/app/review', title: '审核与批复中心', desc: '处理待初审与待批复需求', icon: DocumentChecked },
      { path: '/app/fulfillment', title: '履约漏斗与跟催', desc: '全平台认领转化与超时分析', icon: Filter },
      { path: '/app/warehouse', title: '仓储驾驶舱', desc: '仓库容量与出入库状态', icon: OfficeBuilding },
      { path: '/app/volunteers', title: '志愿者官方授权核验', desc: '线下授权文件核验与撤销', icon: Avatar },
      { path: '/app/users', title: '用户与审计日志', desc: '角色概览与操作审计追溯', icon: DocumentChecked },
      { path: '/app/exports', title: '统计与导出中心', desc: '多格式全量业务报表下载', icon: Download },
    ],
  }
  return map[r] || []
})

const todoItems = computed(() => {
  const items: any[] = []
  const r = primaryRole.value
  if (r === 'reviewer' || r === 'admin') {
    if (counts.value.pendingReview) items.push({ tag: '初审', level: 'warn', title: `${counts.value.pendingReview} 项需求等待初审`, desc: '核验机构、物资明细与佐证材料', to: '/app/review?status=PENDING_REVIEW' })
    if (counts.value.pendingApproval) items.push({ tag: '批复', level: 'orange', title: `${counts.value.pendingApproval} 项需求已通过初审待批复`, desc: '批复时可调整各项物资批复数量', to: '/app/review?status=PENDING_APPROVAL' })
  }
  if (r === 'demand' || r === 'admin') {
    const expiredPending = claims.value.filter((c) => c.status === 'PENDING_SHIPMENT' && Number(c.remaining_hours ?? 99) < 4).length
    if (expiredPending) items.push({ tag: '跟催', level: 'orange', title: `${expiredPending} 笔认领临近填单截止`, desc: '尽快发送提醒，超时将自动释放', to: '/app/fulfillment' })
    const returned = demands.value.filter((d) => d.status === 'RETURNED').length
    if (returned) items.push({ tag: '补正', level: 'warn', title: `${returned} 项需求被退回补正`, desc: '查看审核意见并修改后重新提交', to: '/app/demands' })
    if (counts.value.pendingTasks && (r === 'demand' || r === 'admin')) items.push({ tag: '志愿', level: 'info', title: `${counts.value.pendingTasks} 项志愿岗位申请待审批`, desc: '审核岗位包范围、有效期与工作内容', to: '/app/volunteers' })
  }
  if (r === 'warehouse' || r === 'admin') {
    if (counts.value.inboundPending) items.push({ tag: '入库', level: 'warn', title: `${counts.value.inboundPending} 张入库清点单待责任人确认`, desc: '确认后正式计入仓库可用库存', to: '/app/inbound' })
    if (counts.value.outboundPending) items.push({ tag: '出库', level: 'info', title: `${counts.value.outboundPending} 张出库单已预占待出库`, desc: '确认出库后生成调拨运单', to: '/app/outbound' })
  }
  if (r === 'volunteer') {
    if (!myOfficialProfile.value || myOfficialProfile.value.official_status !== 'VERIFIED') items.push({ tag: '授权', level: 'warn', title: '建议完成官方线下授权核验', desc: '提交线下机构授权证明，供平台管理员核验', to: '/app/volunteers' })
    if (counts.value.pendingTasks) items.push({ tag: '进度', level: 'info', title: `${counts.value.pendingTasks} 项岗位协作申请正在审批`, desc: '审批通过后岗位包权限自动生效', to: '/app/volunteers' })
    items.push({ tag: '协助', level: 'green', title: '可协助代报需求或到货清点草稿', desc: '草稿仅由对应责任人确认后生效', to: '/app/drafts', btn: '去协助' })
  }
  if (r === 'admin' && counts.value.officialPending) items.push({ tag: '核验', level: 'orange', title: `${counts.value.officialPending} 名志愿者待核验官方线下授权`, desc: '核验授权文号、范围与有效期', to: '/app/volunteers' })
  return items
})

const trendOption = computed(() => {
  const trend = overview.value.trend || []
  return {
    tooltip: { trigger: 'axis' },
    legend: { data: ['认领意向(非实物)', '发运', '已签收', '分发'], top: 0 },
    grid: { left: 10, right: 16, top: 38, bottom: 10, containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: trend.map((t: any) => String(t.date).slice(5)) },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f3' } } },
    series: [
      { name: '认领意向(非实物)', type: 'line', smooth: true, data: trend.map((t: any) => t.claimed), lineStyle: { type: 'dashed', color: '#8aa6ad' }, itemStyle: { color: '#8aa6ad' } },
      { name: '发运', type: 'line', smooth: true, data: trend.map((t: any) => t.shipped), itemStyle: { color: '#e9783d' } },
      { name: '已签收', type: 'line', smooth: true, data: trend.map((t: any) => t.received), itemStyle: { color: '#176b63' }, areaStyle: { color: 'rgba(23,107,99,0.08)' } },
      { name: '分发', type: 'line', smooth: true, data: trend.map((t: any) => t.distributed), itemStyle: { color: '#4d8ea8' } },
    ],
  }
})

const funnelOption = computed(() => {
  const f = overview.value.funnel || {}
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人' },
    series: [{
      type: 'bar',
      barWidth: 22,
      data: [f.total_claim_people || 0, f.waybill_people || 0, f.received_people || 0],
      label: { show: true, position: 'right', formatter: '{c} 人' },
      itemStyle: { borderRadius: [0, 8, 8, 0], color: (p: any) => ['#4d8ea8', '#e9783d', '#176b63'][p.dataIndex] },
    }],
    grid: { left: 10, right: 48, top: 16, bottom: 10, containLabel: true },
    xAxis: { type: 'value', splitLine: { show: false } },
    yAxis: { type: 'category', inverse: true, data: ['累计认领意向', '已填运单发运', '已到货签收'], axisLine: { show: false }, axisTick: { show: false } },
  }
})

async function loadDonor() {
  const [c, a] = await Promise.allSettled([http.get('/claims', { params: { mine: true } }), http.get('/achievements/me')])
  if (c.status === 'fulfilled') claims.value = c.value.data || []
  if (a.status === 'fulfilled') achievements.value = a.value.data || {}
}

async function loadAll() {
  if (primaryRole.value === 'donor') {
    loadDonor()
    return
  }
  const reqs: Promise<any>[] = [
    http.get('/stats/overview'),
    http.get('/demands', { params: primaryRole.value === 'demand' ? { mine: true } : (primaryRole.value === 'reviewer' || primaryRole.value === 'admin') ? { manage: true } : {} }),
    http.get('/claims', { params: primaryRole.value === 'demand' || primaryRole.value === 'admin' ? {} : { mine: true } }),
  ]
  if (hasRole('warehouse', 'admin')) reqs.push(http.get('/warehouse/inbound'), http.get('/warehouse/outbound'))
  if (hasRole('volunteer', 'demand', 'admin')) reqs.push(http.get('/volunteer-tasks'), http.get('/volunteers'))
  if (primaryRole.value === 'volunteer') reqs.push(http.get('/achievements/me'))
  const results = await Promise.allSettled(reqs)
  if (results[0].status === 'fulfilled') overview.value = results[0].value.data || {}
  if (results[1].status === 'fulfilled') demands.value = results[1].value.data || []
  if (results[2].status === 'fulfilled') claims.value = results[2].value.data || []
  const resultData = (i: number) => {
    const r: PromiseSettledResult<any> | undefined = results[i]
    return r && r.status === 'fulfilled' ? r.value?.data : undefined
  }
  let idx = 3
  if (hasRole('warehouse', 'admin')) {
    inbound.value = resultData(idx) || []
    idx++
    outbound.value = resultData(idx) || []
    idx++
  }
  if (hasRole('volunteer', 'demand', 'admin')) {
    tasks.value = resultData(idx) || []
    idx++
    volunteers.value = resultData(idx) || []
    idx++
  }
  if (primaryRole.value === 'volunteer') achievements.value = resultData(idx) || {}
  void statusLabel
}

onMounted(loadAll)
</script>

<style scoped>
.wb-hero {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
  padding: 32px 36px;
  border-radius: 24px;
  background:
    radial-gradient(circle at 92% 15%, rgba(233, 120, 61, 0.28), transparent 30%),
    radial-gradient(circle at 15% 100%, rgba(58, 181, 153, 0.22), transparent 35%),
    linear-gradient(130deg, #123c3a, #176b63);
  color: #fff;
  box-shadow: 0 20px 40px -20px rgba(18, 60, 58, 0.45);
}
.wb-hero h1 {
  margin: 14px 0 10px;
  font-size: clamp(26px, 3vw, 36px);
  letter-spacing: -0.03em;
}
.wb-hero p {
  margin: 0;
  max-width: 720px;
  color: rgba(255, 255, 255, 0.75);
  line-height: 1.7;
  font-size: 14px;
}
.hero-pill {
  display: inline-flex;
  padding: 5px 12px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 700;
  background: rgba(255, 255, 255, 0.15);
  border: 1px solid rgba(255, 255, 255, 0.2);
}
.hero-pill.subtle {
  background: rgba(0, 0, 0, 0.12);
  color: rgba(255, 255, 255, 0.82);
}
.hero-tags {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}
.hero-tags span {
  font-size: 11.5px;
  color: #c6f5e8;
}
.hero-tags span::before {
  content: '✓';
  margin-right: 4px;
}
.hero-cta-col {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.glass-btn {
  background: rgba(255, 255, 255, 0.12) !important;
  color: #fff !important;
  border-color: rgba(255, 255, 255, 0.26) !important;
}
.m-0 { margin: 0; }
.mb-16 { margin-bottom: 16px; }
.mr-4 { margin-right: 4px; }
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
.flex-1 { flex: 1; }
.min-w-0 { min-width: 0; }
.charts-row {
  display: grid;
  grid-template-columns: 1.25fr 0.75fr;
  gap: 20px;
}
.volunteer-role-panel {
  display: flex;
  align-items: center;
  gap: 18px;
  background: linear-gradient(135deg, #fff, #f0f8f5);
}
.volunteer-role-panel p {
  margin: 6px 0 0;
  color: #5d7279;
  font-size: 13px;
}
.volunteer-illustration {
  width: 64px;
  height: 64px;
  border-radius: 20px;
  background: #e2f4ee;
  color: #176b63;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.quick-entry-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}
.quick-entry {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border-radius: 15px;
  background: #f6f9f9;
  border: 1px solid rgba(20, 42, 51, 0.06);
  cursor: pointer;
  transition: all 0.2s ease;
}
.quick-entry:hover {
  background: #eef8f5;
  border-color: rgba(23, 107, 99, 0.25);
}
.qe-icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: #fff;
  color: #176b63;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: var(--shadow-xs);
}
.quick-entry strong {
  font-size: 13.5px;
  display: block;
}
.quick-entry p {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: #7a8b91;
}
.qe-arrow {
  margin-left: auto;
  color: #a5b3b8;
}
.todo-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.todo-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 13px;
  background: #f7fafa;
}
.todo-row strong {
  font-size: 13px;
}
.todo-row p {
  margin: 2px 0 0;
  font-size: 11.5px;
  color: #7a8b91;
}
.todo-badge {
  padding: 3px 8px;
  border-radius: 8px;
  font-size: 11px;
  font-weight: 700;
  flex-shrink: 0;
  background: #eef3f3;
  color: #53686f;
}
.todo-badge.warn { background: #fff4e5; color: #b66d14; }
.todo-badge.orange { background: #ffede2; color: #cf5a20; }
.todo-badge.green { background: #e5f5ef; color: #23785b; }
.quick-tiles {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.quick-tiles button {
  border: 1px solid var(--line);
  background: #f7fafa;
  border-radius: 14px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  color: #176b63;
  font-weight: 700;
  cursor: pointer;
}
@media (max-width: 1000px) {
  .charts-row { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .wb-hero { padding: 24px 20px; }
  .quick-entry-grid { grid-template-columns: 1fr; }
  .volunteer-role-panel { flex-direction: column; align-items: flex-start; }
}
</style>
