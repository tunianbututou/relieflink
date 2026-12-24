<template>
  <div>
    <div class="page-head">
      <div>
        <h2>履约漏斗与认领跟催</h2>
        <p>紧盯“认领意向 → 已填运单（待揽收）→ 揽收在途 → 到货签收”转化，及时释放超时占用，科学看待饱和增援。</p>
      </div>
      <div class="flex-center gap-10 flex-wrap">
        <el-select v-model="selectedDemandId" clearable placeholder="全部管辖需求（可单选聚焦）" style="width: 280px">
          <el-option v-for="d in demands" :key="d.id" :label="d.title" :value="d.id" />
        </el-select>
        <el-button round :icon="Refresh" @click="loadAll">刷新</el-button>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">剩余实物缺口</span><span class="stat-icon"><FirstAidKit /></span></div>
        <div class="stat-value num">{{ fmtNum(agg.remainingGap) }}<small>件/单位</small></div>
        <div class="stat-foot">按已签收实物口径计算</div>
      </div>
      <div class="stat-card accent-orange">
        <div class="stat-card-top"><span class="stat-label">待发货意向占用</span><span class="stat-icon orange"><Clock /></span></div>
        <div class="stat-value num text-orange">{{ fmtNum(agg.unshippedQty) }}<small>件/单位</small></div>
        <div class="stat-foot"><span>{{ agg.unshippedPeople }} 人待填运单 · 未计入实物到位</span></div>
      </div>
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">在途 + 发运覆盖率</span><span class="stat-icon blue"><Van /></span></div>
        <div class="stat-value num">{{ fmtRate(agg.coverageRate) }}</div>
        <div class="stat-foot">独立参考指标，与实物到位分开</div>
      </div>
      <div class="stat-card accent-dark">
        <div class="stat-card-top"><span class="stat-label">超时未填单已释放</span><span class="stat-icon"><RefreshLeft /></span></div>
        <div class="stat-value num">{{ agg.expiredCount }}<small>单</small></div>
        <div class="stat-foot">自动释放意向，不记为已捐</div>
      </div>
    </div>

    <div class="grid-2 mt-20 charts-pair">
      <div class="panel">
        <div class="flex-between mb-12"><h3 class="m-0">人数转化漏斗</h3><span class="pill">人数口径</span></div>
        <EChart :option="funnelOption" height="280" />
      </div>
      <div class="panel">
        <div class="flex-between mb-12"><h3 class="m-0">发运覆盖 vs 实物到位对比</h3><span class="pill pill-green">数量口径</span></div>
        <EChart :option="compareOption" height="280" />
      </div>
    </div>

    <div class="notice-strip warning mt-20">
      <el-icon color="#e9783d" size="20" class="shrink-0"><InfoFilled /></el-icon>
      <div><strong>允许饱和增援解释：</strong>当需求发运覆盖率达到或超过 100% 时，系统仍允许爱心人士认领“饱和增援”，但会进行显著提示和二次确认。需求方可将多余物资统筹调配到同事件其他紧缺点位，或联系捐赠人改配，避免善意被直接拒绝。发运覆盖率按“已填运单量 ÷ 批复需求量”计算且不封顶，超过 100% 的部分即为超额认领/饱和增援，不代表实物已超额到位。</div>
    </div>

    <div v-if="saturatedDemands.length" class="panel mt-20 saturation-panel">
      <div class="flex-between mb-12"><h3 class="m-0">发运已覆盖需求 · 统筹改配参考</h3><span class="pill pill-orange">{{ saturatedDemands.length }} 项</span></div>
      <div class="saturation-grid">
        <div v-for="d in saturatedDemands" :key="d.id" class="sat-card">
          <div class="flex-between"><strong>{{ d.title }}</strong><span class="text-orange font-bold" :title="Number(d.stats?.shipment_coverage_rate || 0) > 100 ? '含超额认领/饱和增援，数值保留真实运单覆盖比例未封顶' : ''">{{ fmtRate(d.stats?.shipment_coverage_rate) }}<small v-if="Number(d.stats?.shipment_coverage_rate || 0) > 100" class="fs-11">（含增援）</small></span></div>
          <p>实物到位 {{ fmtRate(d.stats?.fulfillment_rate) }} · 剩余缺口 {{ fmtNum(d.stats?.remaining_gap_qty) }} · 策略 {{ d.saturation_policy || 'ALLOW' }}</p>
          <el-button size="small" plain type="primary" @click="router.push(`/demands/${d.id}`)">查看公开页</el-button>
        </div>
      </div>
    </div>

    <div class="panel mt-20 claims-panel">
      <div class="flex-between flex-wrap gap-12 mb-16">
        <div>
          <h3 class="m-0">认领明细与超时跟催</h3>
          <p class="text-muted fs-12 m-0 mt-4">待发货认领可一键发送催填提醒；取消操作需权限允许，捐赠人本人也可在“我的捐助”自助取消。</p>
        </div>
        <div class="flex-center gap-8 flex-wrap">
          <el-button type="primary" plain size="small" :disabled="!pendingClaims.length" @click="remindBatch">一键提醒待发货（{{ pendingClaims.length }}）</el-button>
        </div>
      </div>

      <div class="flex-between flex-wrap gap-12 mb-12">
        <el-tabs v-model="claimStatus" class="claim-tabs" @tab-change="loadClaims">
          <el-tab-pane label="待发货" name="PENDING_SHIPMENT" />
          <el-tab-pane label="已填运单" name="SHIPPED" />
          <el-tab-pane label="已签收" name="RECEIVED" />
          <el-tab-pane label="超时释放" name="EXPIRED" />
          <el-tab-pane label="全部状态" name="ALL" />
        </el-tabs>
        <el-input v-model="claimKeyword" clearable size="small" placeholder="搜索捐赠人、单号、需求" style="width: 230px" :prefix-icon="Search" />
      </div>

      <el-table :data="filteredClaims" v-loading="claimsLoading" style="width: 100%">
        <el-table-column label="认领单 / 捐赠人" min-width="190">
          <template #default="{ row }"><strong class="num">{{ row.code }}</strong><div class="fs-12 text-muted mt-4">{{ row.donor_name || '爱心人士' }}<span v-if="row.anonymous">（匿名）</span></div></template>
        </el-table-column>
        <el-table-column label="关联需求" prop="demand_title" min-width="200" show-overflow-tooltip />
        <el-table-column label="认领物资" min-width="190">
          <template #default="{ row }">{{ (row.items || []).map((i: any) => `${i.item_name}×${i.qty}`).join('、') }}</template>
        </el-table-column>
        <el-table-column label="状态（认领 / 运单）" width="180"><template #default="{ row }"><div class="flex-center gap-6 flex-wrap"><StatusTag :status="row.status" kind="claim" /><StatusTag v-if="row.status === 'SHIPPED' && row.shipment_status" :status="row.shipment_status" kind="shipment" /></div></template></el-table-column>
        <el-table-column label="剩余时限" min-width="180">
          <template #default="{ row }">
            <template v-if="row.status === 'PENDING_SHIPMENT'">
              <div class="flex-between fs-12 mb-8"><span>{{ cInfo(row).expired ? '已超时' : cInfo(row).text }}</span><el-icon v-if="cInfo(row).urgent" color="#e9783d"><BellFilled /></el-icon></div>
              <el-progress :percentage="remainPercent(row)" :show-text="false" :stroke-width="6" :color="cInfo(row).urgent ? '#e9783d' : '#176b63'" />
            </template>
            <span v-else class="fs-12 text-muted">{{ row.waybill_no ? `单号 ${row.waybill_no}` : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="填单截止" width="155"><template #default="{ row }">{{ fmtTime(row.expires_at) }}</template></el-table-column>
        <el-table-column label="揽收时间" width="155"><template #default="{ row }"><span class="fs-12" :class="{ 'text-muted': !row.picked_at }">{{ row.picked_at ? fmtTime(row.picked_at) : (row.status === 'SHIPPED' && row.shipment_status === 'WAYBILL_FILLED' ? '待揽收' : '—') }}</span></template></el-table-column>
        <el-table-column v-if="claimStatus === 'PENDING_SHIPMENT' || claimStatus === 'ALL'" label="跟催操作" width="180" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'PENDING_SHIPMENT'">
              <el-button link :type="remindedIds.includes(row.id) ? 'info' : 'warning'" size="small" @click="remindOne(row)">{{ remindedIds.includes(row.id) ? '已提醒' : '一键提醒' }}</el-button>
              <el-button link type="danger" size="small" @click="cancelOne(row)">取消</el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!claimsLoading && !filteredClaims.length" description="当前筛选条件下暂无认领记录" :image-size="72" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, ElNotification } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import { hasRole } from '../../auth'
import { countdownInfo, fmtNum, fmtRate, fmtTime } from '../../utils/format'
import StatusTag from '../../components/StatusTag.vue'
import EChart from '../../components/EChart.vue'

const router = useRouter()
const demands = ref<any[]>([])
const claims = ref<any[]>([])
const selectedDemandId = ref<any>(null)
const claimStatus = ref('PENDING_SHIPMENT')
const claimKeyword = ref('')
const claimsLoading = ref(false)
const remindedIds = ref<any[]>([])

const scopedDemands = computed(() => (selectedDemandId.value ? demands.value.filter((d) => d.id === selectedDemandId.value) : demands.value))

const agg = computed(() => {
  const list = scopedDemands.value
  const sum = (fn: (d: any) => number) => list.reduce((acc, d) => acc + Number(fn(d) || 0), 0)
  const required = sum((d) => d.stats?.required_qty)
  const coverage = required ? (sum((d) => d.stats?.in_transit_qty) / required) * 100 : 0
  return {
    remainingGap: sum((d) => d.stats?.remaining_gap_qty),
    unshippedQty: sum((d) => d.stats?.unshipped_claim_qty),
    unshippedPeople: sum((d) => d.stats?.unshipped_people),
    coverageRate: sum((d) => Number(d.stats?.shipment_coverage_rate || 0)) / (list.length || 1) || coverage,
    expiredCount: sum((d) => d.stats?.expired_count),
    totalClaimPeople: sum((d) => d.stats?.total_claim_people),
    waybillPeople: sum((d) => d.stats?.waybill_people),
    receivedPeople: sum((d) => d.stats?.received_people),
  }
})

const filteredClaims = computed(() => {
  let list = claims.value
  if (selectedDemandId.value) list = list.filter((c) => String(c.demand_id) === String(selectedDemandId.value))
  if (claimStatus.value !== 'ALL') list = list.filter((c) => c.status === claimStatus.value)
  if (claimKeyword.value) {
    const q = claimKeyword.value.toLowerCase()
    list = list.filter((c) => `${c.code}${c.donor_name}${c.demand_title}${c.waybill_no || ''}`.toLowerCase().includes(q))
  }
  return list
})

const pendingClaims = computed(() => {
  let list = claims.value.filter((c) => c.status === 'PENDING_SHIPMENT')
  if (selectedDemandId.value) list = list.filter((c) => String(c.demand_id) === String(selectedDemandId.value))
  return list
})

const saturatedDemands = computed(() => demands.value.filter((d) => Number(d.stats?.shipment_coverage_rate || 0) >= 100))

const funnelOption = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}：{c} 人' },
  series: [{
    type: 'funnel',
    top: 8,
    bottom: 8,
    left: '10%',
    width: '80%',
    sort: 'none',
    minSize: '35%',
    gap: 5,
    label: { color: '#fff', fontWeight: 700, formatter: '{b}\n{c} 人' },
    itemStyle: { borderRadius: 8 },
    data: [
      { name: '累计认领意向', value: agg.value.totalClaimPeople, itemStyle: { color: '#4d8ea8' } },
      { name: '已填运单人数', value: agg.value.waybillPeople, itemStyle: { color: '#e9783d' } },
      { name: '已到货签收人数', value: agg.value.receivedPeople, itemStyle: { color: '#176b63' } },
    ],
  }],
}))

const compareOption = computed(() => {
  const items = scopedDemands.value.slice(0, 8)
  return {
    tooltip: { trigger: 'axis', valueFormatter: (v: any) => `${v}%` },
    legend: { data: ['发运覆盖率', '实物到位率'], top: 0 },
    grid: { left: 10, right: 20, top: 38, bottom: 10, containLabel: true },
    xAxis: { type: 'category', data: items.map((d) => String(d.title).slice(0, 7)), axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', max: (val: any) => Math.max(100, Math.ceil(val.max / 50) * 50), splitLine: { lineStyle: { color: '#eef3f3' } } },
    series: [
      { name: '发运覆盖率', type: 'bar', data: items.map((d) => Number(d.stats?.shipment_coverage_rate || 0)), itemStyle: { color: '#e9783d', borderRadius: [5, 5, 0, 0] }, barWidth: 16 },
      { name: '实物到位率', type: 'bar', data: items.map((d) => Number(d.stats?.fulfillment_rate || 0)), itemStyle: { color: '#176b63', borderRadius: [5, 5, 0, 0] }, barWidth: 16 },
    ],
  }
})

function cInfo(row: any) {
  return countdownInfo(row.expires_at, row.remaining_hours)
}
function remainPercent(row: any) {
  const h = Number(row.remaining_hours || 0)
  return Math.max(2, Math.min(100, (h / 24) * 100))
}

async function loadDemands() {
  try {
    const params = hasRole('demand') && !hasRole('admin') ? { mine: true } : {}
    const res = await http.get('/demands', { params })
    demands.value = res.data || []
  } catch (err) {
    toastError(err, '加载需求失败')
  }
}

async function loadClaims() {
  claimsLoading.value = true
  try {
    const params: any = {}
    if (claimStatus.value !== 'ALL') params.status = claimStatus.value
    const res = await http.get('/claims', { params })
    claims.value = Array.isArray(res.data) ? res.data : []
  } catch (err) {
    toastError(err, '加载认领明细失败（部分非本人认领可能受权限限制）')
    claims.value = []
  } finally {
    claimsLoading.value = false
  }
}

function loadAll() {
  loadDemands()
  loadClaims()
}

function remindOne(row: any) {
  if (!remindedIds.value.includes(row.id)) remindedIds.value.push(row.id)
  ElNotification.success({
    title: '催填运单提醒已发出',
    message: `已提醒 ${row.donor_name || '捐赠人'} 尽快为「${row.demand_title}」填写运单号，截止 ${fmtTime(row.expires_at)}（演示记录）`,
    duration: 4500,
  })
}

function remindBatch() {
  const fresh = pendingClaims.value.filter((c) => !remindedIds.value.includes(c.id))
  for (const c of fresh) remindedIds.value.push(c.id)
  ElMessage.success(`已向 ${pendingClaims.value.length} 笔待发货认领发出催填提醒（本次新增 ${fresh.length} 笔）`)
}

async function cancelOne(row: any) {
  try {
    const { value } = await ElMessageBox.prompt('确认释放这笔超时或异常认领？取消后不计为已捐。', '取消认领意向', {
      type: 'warning',
      inputValue: '超时未发货 / 需求方统筹释放意向占用',
      inputValidator: (v: string) => Boolean(v && v.trim()) || '请填写原因',
    })
    await http.post(`/claims/${row.id}/cancel`, { reason: value.trim() })
    ElMessage.success('认领意向已释放')
    loadClaims()
  } catch (err: any) {
    if (err === 'cancel' || err === 'close') return
    toastError(err, '取消失败：通常需捐赠人本人在“我的捐助”取消或等待超时自动释放')
  }
}

onMounted(loadAll)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.charts-pair { gap: 20px; }
.shrink-0 { flex-shrink: 0; }
.m-0 { margin: 0; }
.mt-4 { margin-top: 4px; }
.fs-12 { font-size: 12px; }
.saturation-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.sat-card { padding: 14px 16px; border-radius: 14px; background: #fff8f1; border: 1px solid rgba(233, 120, 61, 0.2); }
.sat-card strong { font-size: 13.5px; max-width: 70%; }
.sat-card p { margin: 8px 0 10px; font-size: 12px; color: #6b5c50; }
.claims-panel { padding: 20px; }
.claim-tabs { flex: 1; }
.claim-tabs :deep(.el-tabs__header) { margin-bottom: 0; }
@media (max-width: 1100px) { .saturation-grid { grid-template-columns: 1fr; } }
</style>
