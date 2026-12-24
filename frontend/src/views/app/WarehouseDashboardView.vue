<template>
  <div>
    <div class="page-head">
      <div>
        <h2>仓储运营驾驶舱</h2>
        <p>总览各救灾仓库库容、出入库待办与库存健康度，严格区分“实物入库”与“在途预报”。</p>
      </div>
      <div class="flex-center gap-12 flex-wrap">
        <el-button round :icon="Refresh" :loading="loading" @click="loadAll">刷新</el-button>
        <el-button type="primary" round @click="router.push('/app/inbound')"><el-icon class="mr-4"><Upload /></el-icon>新建入库</el-button>
        <el-button class="btn-orange" type="primary" round @click="router.push('/app/outbound')"><el-icon class="mr-4"><ShoppingCart /></el-icon>新建出库</el-button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="stat-card accent-dark">
        <div class="stat-card-top"><span class="stat-label">库内实物总量</span><span class="stat-icon"><Box /></span></div>
        <div class="stat-value num">{{ fmtNum(totalStock) }}<small>件/单位</small></div>
        <div class="stat-foot">可用 {{ fmtNum(availableStock) }} · 预占 {{ fmtNum(reservedStock) }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">待确认入库</span><span class="stat-icon blue"><Upload /></span></div>
        <div class="stat-value num">{{ pendingInbound.length }}<small>单</small></div>
        <div class="stat-foot">需仓库责任人清点复核后过账</div>
      </div>
      <div class="stat-card accent-orange">
        <div class="stat-card-top"><span class="stat-label">待处理出库</span><span class="stat-icon orange"><ShoppingCart /></span></div>
        <div class="stat-value num text-orange">{{ pendingOutbound.length }}<small>单</small></div>
        <div class="stat-foot">已预占库存 · 待出库确认/签收</div>
      </div>
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">库存预警条目</span><span class="stat-icon"><WarningFilled /></span></div>
        <div class="stat-value num">{{ alertItems.length }}<small>项</small></div>
        <div class="stat-foot">临期、待检、冻结或残损批次</div>
      </div>
    </div>

    <h3 class="block-title mt-24 mb-12">在管仓库与库容负载</h3>
    <div v-if="warehouses.length" class="wh-grid">
      <div v-for="w in warehouses" :key="w.id" class="panel wh-card">
        <div class="flex-between">
          <div>
            <span class="pill pill-green">{{ w.code || 'WH' }}</span>
            <h4 class="wh-name">{{ w.name }}</h4>
          </div>
          <el-tag size="small" type="info" effect="plain" round>{{ whTypeLabel(w.type) }}</el-tag>
        </div>
        <p class="text-muted fs-13 m-0 mt-8">{{ w.region || '—' }} · {{ w.address || '地址待完善' }}</p>
        <div class="wh-cap-row mt-16">
          <div class="flex-between fs-13 mb-4">
            <span class="text-muted">库容使用率</span>
            <strong class="num">{{ capacityRate(w).toFixed(1) }}%</strong>
          </div>
          <el-progress :percentage="rateBar(capacityRate(w))" :stroke-width="10" :color="capacityColor(capacityRate(w))" :show-text="false" />
          <div class="flex-between text-muted fs-12 mt-8">
            <span>已用 {{ fmtNum(w.used_capacity) }} / 设计 {{ fmtNum(w.capacity) }}</span>
            <span>当前账面 {{ fmtNum(w.stock_total) }}</span>
          </div>
        </div>
        <div class="wh-foot mt-12">
          <span class="fs-12 text-muted">负责人：{{ w.manager_name || '—' }}</span>
          <el-button link type="primary" size="small" @click="router.push({ path: '/app/inventory', query: { warehouse_id: String(w.id) } })">查看库存 →</el-button>
        </div>
        <div v-if="zonesText(w)" class="zones-text">库区分区：{{ zonesText(w) }}</div>
      </div>
    </div>
    <el-empty v-else-if="!loading" description="暂无仓库数据" :image-size="80" />

    <div class="grid-2 mt-24 dashboard-grid">
      <div class="panel">
        <div class="flex-between mb-16">
          <h3 class="m-0">库存品类分布（按账面数量）</h3>
          <el-button link type="primary" @click="router.push('/app/inventory')">进入台账 →</el-button>
        </div>
        <EChart v-if="categoryPieOption" :option="categoryPieOption" height="300" />
        <el-empty v-else description="暂无库存数据可绘图" :image-size="80" />
      </div>

      <div class="panel">
        <div class="flex-between mb-16">
          <h3 class="m-0">待办确认任务（仅限指定责任人过账）</h3>
          <span class="pill pill-orange">双人复核 · 权责清晰</span>
        </div>
        <div class="todo-section">
          <div class="todo-head flex-between">
            <strong>入库待确认（{{ pendingInbound.length }}）</strong>
            <el-button link size="small" @click="router.push('/app/inbound')">全部</el-button>
          </div>
          <div v-if="pendingInbound.length" class="todo-list">
            <div v-for="it in pendingInbound.slice(0, 4)" :key="it.id" class="todo-item">
              <div class="min-w-0">
                <strong class="fs-13">{{ it.code || `RK-${it.id}` }} · {{ it.warehouse_name || '指定仓库' }}</strong>
                <div class="text-muted fs-12 mt-4">{{ summaryItems(it.items) }} · 创建人 {{ it.created_by_name || '—' }}</div>
              </div>
              <el-button size="small" type="primary" plain round @click="router.push('/app/inbound')">去确认</el-button>
            </div>
          </div>
          <p v-else class="text-muted fs-13 m-0 py-4">当前无待确认入库单</p>
        </div>

        <el-divider />

        <div class="todo-section">
          <div class="todo-head flex-between">
            <strong>出库预占 / 待签收（{{ pendingOutbound.length }}）</strong>
            <el-button link size="small" @click="router.push('/app/outbound')">全部</el-button>
          </div>
          <div v-if="pendingOutbound.length" class="todo-list">
            <div v-for="it in pendingOutbound.slice(0, 4)" :key="it.id" class="todo-item">
              <div class="min-w-0">
                <strong class="fs-13">{{ it.code || `CK-${it.id}` }} → {{ it.destination || '需求现场' }}</strong>
                <div class="text-muted fs-12 mt-4">{{ summaryItems(it.items) }} · {{ statusLabel(it.status, 'outbound') }}</div>
              </div>
              <el-button size="small" class="btn-orange" type="primary" plain round @click="router.push('/app/outbound')">处理</el-button>
            </div>
          </div>
          <p v-else class="text-muted fs-13 m-0 py-4">当前无待处理出库单</p>
        </div>
      </div>
    </div>

    <div class="panel mt-24">
      <div class="flex-between mb-16">
        <div>
          <h3 class="m-0">库存健康与预警明细</h3>
          <p class="text-muted fs-13 m-0 mt-4">临期（30 天内到期）、非合格状态（待检 / 冻结 / 残损）批次优先处理</p>
        </div>
        <el-button round plain @click="router.push('/app/inventory')">库存台账筛选</el-button>
      </div>
      <el-table v-if="alertItems.length" :data="alertItems.slice(0, 10)" size="small" style="width: 100%">
        <el-table-column prop="warehouse_name" label="仓库" min-width="140" />
        <el-table-column prop="item_name" label="物资名称" min-width="140" />
        <el-table-column prop="batch_no" label="批次号" min-width="120" />
        <el-table-column label="质量状态" width="110">
          <template #default="{ row }">
            <el-tag v-if="row.quality_status" :type="qualityTagType(row.quality_status)" size="small" round>{{ qualityLabel(row.quality_status) }}</el-tag>
            <span v-else>合格</span>
          </template>
        </el-table-column>
        <el-table-column prop="expiry_date" label="有效期至" width="130" />
        <el-table-column prop="available_qty" label="可用数量" width="100" />
        <el-table-column label="预警原因" min-width="160">
          <template #default="{ row }"><span class="text-orange fs-12">{{ alertReason(row) }}</span></template>
        </el-table-column>
      </el-table>
      <el-empty v-else description="库存状态良好，暂无临期或异常批次预警" :image-size="80" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh, Upload, ShoppingCart, Box, WarningFilled } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import EChart from '../../components/EChart.vue'
import { fmtNum, rateBar, statusLabel } from '../../utils/format'

const router = useRouter()
const loading = ref(false)
const warehouses = ref<any[]>([])
const inventory = ref<any[]>([])
const inboundList = ref<any[]>([])
const outboundList = ref<any[]>([])
const overview = ref<any>({})

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const totalStock = computed(() => inventory.value.reduce((sum, i) => sum + Number(i.quantity || 0), 0))
const availableStock = computed(() => inventory.value.reduce((sum, i) => sum + Number(i.available_qty ?? (Number(i.quantity || 0) - Number(i.reserved_qty || 0))), 0))
const reservedStock = computed(() => inventory.value.reduce((sum, i) => sum + Number(i.reserved_qty || 0), 0))

const pendingInbound = computed(() => inboundList.value.filter((i) => i.status === 'PENDING_CONFIRM' || i.status === 'DRAFT'))
const pendingOutbound = computed(() => outboundList.value.filter((i) => i.status === 'PENDING_CONFIRM' || i.status === 'SHIPPED' || i.status === 'DRAFT'))

const alertItems = computed(() =>
  inventory.value.filter((i) => {
    const q = i.quality_status || 'QUALIFIED'
    if (q !== 'QUALIFIED') return true
    if (i.expiry_date) {
      const days = (new Date(i.expiry_date).getTime() - Date.now()) / 86400000
      if (!Number.isNaN(days) && days <= 30) return true
    }
    return false
  }),
)

function capacityRate(w: any) {
  const c = Number(w.capacity || 0)
  const u = Number(w.used_capacity ?? w.stock_total ?? 0)
  if (c > 0) return (u / c) * 100
  return 0
}
function capacityColor(rate: number) {
  if (rate >= 90) return '#d95745'
  if (rate >= 75) return '#e9783d'
  return '#176b63'
}

function whTypeLabel(type: string) {
  const map: Record<string, string> = {
    CENTRAL: '中央储备库',
    REGIONAL: '区域枢纽库',
    TEMP: '临时救灾库',
    TRANSIT: '中转集散仓',
  }
  return map[type] || type || '救灾仓库'
}

function zonesText(w: any) {
  const z = w.zones
  if (!z) return ''
  if (Array.isArray(z)) return z.map((item: any) => (typeof item === 'string' ? item : item.name || item.code)).join('、')
  return String(z)
}

function summaryItems(items: any) {
  if (!Array.isArray(items) || !items.length) return '明细见单据'
  return items.map((it) => `${it.item_name}×${it.qty}`).join('，')
}

function qualityLabel(q: string) {
  return ({ QUALIFIED: '合格', PENDING: '待检', FROZEN: '冻结', DAMAGED: '残损' } as Record<string, string>)[q] || q
}
function qualityTagType(q: string) {
  return ({ QUALIFIED: 'success', PENDING: 'warning', FROZEN: 'info', DAMAGED: 'danger' } as Record<string, any>)[q] || 'info'
}
function alertReason(row: any) {
  const reasons: string[] = []
  const q = row.quality_status || 'QUALIFIED'
  if (q !== 'QUALIFIED') reasons.push(`质量状态：${qualityLabel(q)}`)
  if (row.expiry_date) {
    const days = Math.ceil((new Date(row.expiry_date).getTime() - Date.now()) / 86400000)
    if (!Number.isNaN(days) && days <= 30) reasons.push(days < 0 ? '已过期' : `临期（剩 ${days} 天）`)
  }
  return reasons.join('；') || '关注'
}

const categoryPieOption = computed(() => {
  if (!inventory.value.length) return null
  const map: Record<string, number> = {}
  inventory.value.forEach((i) => {
    const key = i.category || i.item_name || '其他'
    map[key] = (map[key] || 0) + Number(i.quantity || 0)
  })
  const data = Object.entries(map).map(([name, value]) => ({ name, value: Math.round(value * 10) / 10 })).sort((a, b) => b.value - a.value)
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, type: 'scroll' },
    color: ['#176b63', '#e9783d', '#3a8ea5', '#7fb69e', '#e8b25a', '#8a6fb8', '#4c6b73'],
    series: [
      {
        type: 'pie',
        radius: ['45%', '70%'],
        center: ['50%', '44%'],
        itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
        label: { show: false },
        data,
      },
    ],
  }
})

async function loadAll() {
  loading.value = true
  const results = await Promise.allSettled([
    http.get('/warehouses'),
    http.get('/inventory'),
    http.get('/warehouse/inbound'),
    http.get('/warehouse/outbound'),
    http.get('/stats/overview'),
  ])
  if (results[0].status === 'fulfilled') warehouses.value = listOf(results[0].value.data)
  if (results[1].status === 'fulfilled') inventory.value = listOf(results[1].value.data)
  if (results[2].status === 'fulfilled') inboundList.value = listOf(results[2].value.data)
  if (results[3].status === 'fulfilled') outboundList.value = listOf(results[3].value.data)
  if (results[4].status === 'fulfilled') overview.value = results[4].value.data || {}
  const firstErr = results.find((r) => r.status === 'rejected') as PromiseRejectedResult | undefined
  if (firstErr && !warehouses.value.length) toastError(firstErr.reason, '部分仓储数据加载失败')
  loading.value = false
}

onMounted(loadAll)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.block-title { font-size: 18px; font-weight: 800; color: #142a33; }
.wh-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; }
.wh-card { display: flex; flex-direction: column; }
.wh-name { display: inline-block; margin: 0 0 0 8px; font-size: 18px; color: #142a33; vertical-align: middle; }
.wh-cap-row { padding: 12px 14px; background: #f6faf9; border-radius: 12px; }
.wh-foot { display: flex; justify-content: space-between; align-items: center; }
.zones-text { margin-top: 8px; font-size: 12px; color: #7a8b91; }
.dashboard-grid { align-items: stretch; }
.todo-head { margin-bottom: 8px; font-size: 14px; color: #223d45; }
.todo-list { display: flex; flex-direction: column; gap: 8px; }
.todo-item { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 12px; background: #f8fafa; }
.min-w-0 { min-width: 0; }
.mr-4 { margin-right: 4px; }
.mt-4 { margin-top: 4px; }
.mt-8 { margin-top: 8px; }
.mt-12 { margin-top: 12px; }
.mt-16 { margin-top: 16px; }
.mt-24 { margin-top: 24px; }
.mb-4 { margin-bottom: 4px; }
.mb-12 { margin-bottom: 12px; }
.mb-16 { margin-bottom: 16px; }
.m-0 { margin: 0; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.py-4 { padding: 4px 0; }
@media (max-width: 1180px) {
  .wh-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 900px) {
  .wh-grid, .dashboard-grid { grid-template-columns: 1fr; }
}
</style>
