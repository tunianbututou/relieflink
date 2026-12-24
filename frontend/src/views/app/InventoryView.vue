<template>
  <div>
    <div class="page-head">
      <div>
        <h2>库存台账与出入库流水</h2>
        <p>按仓库、品类、批次与质量状态精细管理实物库存；区分账面库存、预占库存与可用库存。</p>
      </div>
      <div class="flex-center gap-12 flex-wrap">
        <el-button round :icon="Refresh" @click="fetchInventory(); fetchLedger()">刷新数据</el-button>
        <el-button type="primary" round plain @click="router.push('/app/exports')">导出库存台账报表</el-button>
      </div>
    </div>

    <div class="panel">
      <el-tabs :model-value="tab" @update:model-value="switchTab">
        <el-tab-pane label="库存台账" name="stock">
          <div class="filter-bar mb-16">
            <el-select v-model="filters.warehouse_id" clearable placeholder="全部仓库" style="width: 210px" @change="fetchInventory">
              <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
            </el-select>
            <el-select v-model="filters.quality_status" clearable placeholder="全部质量状态" style="width: 170px" @change="fetchInventory">
              <el-option label="合格" value="QUALIFIED" />
              <el-option label="待检" value="PENDING" />
              <el-option label="冻结" value="FROZEN" />
              <el-option label="残损" value="DAMAGED" />
            </el-select>
            <el-input v-model="filters.keyword" placeholder="搜索物资名称 / 编码 / 批次号" clearable style="width: 250px" :prefix-icon="Search" @keyup.enter="fetchInventory" @clear="fetchInventory" />
            <el-button type="primary" round @click="fetchInventory">查询</el-button>
          </div>

          <div class="kpi-grid compact-kpis mb-16">
            <div class="mini-stat"><span>账面总量</span><strong class="num">{{ fmtNum(sumField('quantity')) }}</strong></div>
            <div class="mini-stat"><span>已预占量</span><strong class="num text-orange">{{ fmtNum(sumField('reserved_qty')) }}</strong></div>
            <div class="mini-stat"><span>可用数量</span><strong class="num text-green">{{ fmtNum(availableSum) }}</strong></div>
            <div class="mini-stat"><span>涉及批次</span><strong class="num">{{ filteredInventory.length }}</strong></div>
          </div>

          <el-table v-loading="invLoading" :data="filteredInventory" style="width: 100%">
            <el-table-column prop="warehouse_name" label="所属仓库" min-width="150">
              <template #default="{ row }">{{ row.warehouse_name || warehouseName(row.warehouse_id) }}</template>
            </el-table-column>
            <el-table-column label="物资 / SKU" min-width="170">
              <template #default="{ row }">
                <strong>{{ row.item_name }}</strong>
                <div class="text-muted fs-12">{{ row.sku || row.category || '—' }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="batch_no" label="批次号" min-width="115">
              <template #default="{ row }">{{ row.batch_no || '—' }}</template>
            </el-table-column>
            <el-table-column label="有效期 / 临期" min-width="135">
              <template #default="{ row }">
                <span>{{ row.expiry_date || '长期' }}</span>
                <el-tag v-if="expiryWarning(row.expiry_date)" type="warning" size="small" effect="plain" round class="ml-tag">{{ expiryWarning(row.expiry_date) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="质量状态" width="95">
              <template #default="{ row }">
                <StatusTag v-if="row.quality_status" :status="row.quality_status" kind="quality" />
                <span v-else class="text-green fs-12">合格</span>
              </template>
            </el-table-column>
            <el-table-column label="指定用途" min-width="120">
              <template #default="{ row }">{{ row.designation || '通用' }}</template>
            </el-table-column>
            <el-table-column label="账面 / 预占 / 可用" min-width="150">
              <template #default="{ row }">
                <strong class="num">{{ fmtNum(row.quantity) }}</strong> /
                <span class="text-orange num">{{ fmtNum(row.reserved_qty) }}</span> /
                <span class="text-green num">{{ fmtNum(row.available_qty ?? availableOf(row)) }}</span>
                <small class="text-muted"> {{ row.unit || '' }}</small>
              </template>
            </el-table-column>
            <el-table-column prop="location_code" label="库位" width="100">
              <template #default="{ row }">{{ row.location_code || '—' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="110" fixed="right">
              <template #default="{ row }">
                <el-button size="small" plain type="warning" round @click="openAdjust(row)">库存调整</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无库存记录" /></template>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="出入库流水" name="ledger">
          <div class="filter-bar mb-16">
            <el-select v-model="ledgerFilters.warehouse_id" clearable placeholder="全部仓库" style="width: 210px" @change="fetchLedger">
              <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
            </el-select>
            <el-select v-model="ledgerFilters.type" clearable placeholder="全部流水类型" style="width: 190px" @change="fetchLedger">
              <el-option label="入库过账" value="INBOUND" />
              <el-option label="出库扣减" value="OUTBOUND" />
              <el-option label="库存调整" value="ADJUST" />
              <el-option label="预占锁定" value="RESERVE" />
              <el-option label="释放预占" value="RELEASE" />
            </el-select>
            <el-button round :icon="Refresh" @click="fetchLedger">刷新流水</el-button>
          </div>

          <el-table v-loading="ledgerLoading" :data="filteredLedger" style="width: 100%">
            <el-table-column label="时间" width="160">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="仓库" min-width="140">
              <template #default="{ row }">{{ warehouseName(row.warehouse_id) }}</template>
            </el-table-column>
            <el-table-column label="业务类型" width="115">
              <template #default="{ row }">
                <el-tag :type="ledgerTagType(row.type)" size="small" round effect="plain">{{ ledgerTypeLabel(row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="ref_code" label="关联单号" min-width="135">
              <template #default="{ row }">{{ row.ref_code || row.ref_id || '—' }}</template>
            </el-table-column>
            <el-table-column label="物资 / 批次" min-width="160">
              <template #default="{ row }">
                <div>{{ row.item_name }}</div>
                <small class="text-muted">{{ row.batch_no || '' }}</small>
              </template>
            </el-table-column>
            <el-table-column label="变动数量" width="110">
              <template #default="{ row }">
                <strong class="num" :class="Number(row.change_qty) >= 0 ? 'text-green' : 'text-orange'">
                  {{ Number(row.change_qty) >= 0 ? '+' : '' }}{{ fmtNum(row.change_qty) }}
                </strong>
              </template>
            </el-table-column>
            <el-table-column label="变动前 → 后" width="130">
              <template #default="{ row }">
                <span v-if="row.before_qty !== undefined && row.after_qty !== undefined" class="num fs-12">{{ fmtNum(row.before_qty) }} → {{ fmtNum(row.after_qty) }}</span>
                <span v-else>—</span>
              </template>
            </el-table-column>
            <el-table-column prop="operator_name" label="经办人" width="110">
              <template #default="{ row }">{{ row.operator_name || '系统' }}</template>
            </el-table-column>
            <el-table-column prop="note" label="备注" min-width="180" show-overflow-tooltip>
              <template #default="{ row }">{{ row.note || '—' }}</template>
            </el-table-column>
            <template #empty><el-empty description="暂无出入库流水" /></template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="adjustVisible" title="库存调整（仅仓库主管 / 管理员）" width="500px">
      <div class="notice-strip warning mb-16">
        <el-icon color="#e9783d" size="18"><WarningFilled /></el-icon>
        <div>库存调整属于敏感操作，仅限仓库主管或管理员执行并记录审计日志，普通协管与志愿者无权使用。</div>
      </div>
      <p class="mt-0 text-muted fs-13">{{ currentRow?.warehouse_name || warehouseName(currentRow?.warehouse_id) }} · <strong>{{ currentRow?.item_name }}</strong>（当前可用 {{ fmtNum(currentRow?.available_qty ?? availableOf(currentRow || {})) }}）</p>
      <el-form label-position="top">
        <el-form-item label="调整类型">
          <el-select v-model="adjustForm.adjust_type" class="w-full">
            <el-option label="盘盈入库" value="GAIN" />
            <el-option label="盘亏核减" value="LOSS" />
            <el-option label="残损报废" value="DAMAGE" />
            <el-option label="状态修正" value="CORRECTION" />
          </el-select>
        </el-form-item>
        <el-form-item label="调整数量（正数增加，负数扣减）" required>
          <el-input-number v-model="adjustForm.delta" :step="1" class="w-full" />
        </el-form-item>
        <el-form-item label="调整原因（必填）" required>
          <el-input v-model="adjustForm.reason" type="textarea" :rows="3" placeholder="请说明盘点差异原因、依据单据编号等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="adjustVisible = false">取消</el-button>
        <el-button type="warning" :loading="adjusting" @click="submitAdjust">提交调整</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Search, WarningFilled } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import StatusTag from '../../components/StatusTag.vue'
import { fmtNum, fmtTime } from '../../utils/format'

const route = useRoute()
const router = useRouter()

const tab = ref(route.query.tab === 'ledger' ? 'ledger' : 'stock')
watch(
  () => route.query.tab,
  (val) => {
    const next = val === 'ledger' ? 'ledger' : 'stock'
    if (next !== tab.value) tab.value = next
  },
)

function switchTab(name: string | number) {
  tab.value = String(name)
  router.replace({ path: '/app/inventory', query: String(name) === 'ledger' ? { tab: 'ledger' } : {} })
  if (name === 'ledger' && !ledger.value.length) fetchLedger()
}

const warehouses = ref<any[]>([])
const inventory = ref<any[]>([])
const ledger = ref<any[]>([])
const invLoading = ref(false)
const ledgerLoading = ref(false)

const filters = reactive<{ warehouse_id: any; quality_status: string; keyword: string }>({ warehouse_id: route.query.warehouse_id || null, quality_status: '', keyword: '' })
const ledgerFilters = reactive<{ warehouse_id: any; type: string }>({ warehouse_id: null, type: '' })

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const availableOf = (row: any) => Number(row.available_qty ?? (Number(row.quantity || 0) - Number(row.reserved_qty || 0)))

const filteredInventory = computed(() => {
  const kw = filters.keyword.trim().toLowerCase()
  return inventory.value.filter((row) => {
    if (kw && !`${row.item_name || ''} ${row.sku || ''} ${row.batch_no || ''}`.toLowerCase().includes(kw)) return false
    return true
  })
})

const filteredLedger = computed(() => {
  if (!ledgerFilters.type) return ledger.value
  return ledger.value.filter((row) => String(row.type).toUpperCase().includes(ledgerFilters.type))
})

const availableSum = computed(() => filteredInventory.value.reduce((s, r) => s + availableOf(r), 0))
const sumField = (field: string) => filteredInventory.value.reduce((s, r) => s + Number(r[field] || 0), 0)

function warehouseName(id: any) {
  return warehouses.value.find((w) => String(w.id) === String(id))?.name || (id ? `仓库 #${id}` : '—')
}

function expiryWarning(date: any) {
  if (!date) return ''
  const days = Math.ceil((new Date(String(date).replace(' ', 'T')).getTime() - Date.now()) / 86400000)
  if (Number.isNaN(days)) return ''
  if (days < 0) return '已过期'
  if (days <= 30) return `剩${days}天`
  return ''
}

function ledgerTypeLabel(type: string) {
  const t = String(type || '').toUpperCase()
  const map: Record<string, string> = {
    INBOUND: '入库过账',
    OUTBOUND: '出库扣减',
    ADJUST: '库存调整',
    RESERVE: '预占锁定',
    RELEASE: '释放预占',
    SIGN: '签收确认',
  }
  if (map[t]) return map[t]
  if (t.includes('IN')) return '入库'
  if (t.includes('OUT')) return '出库'
  return type || '流水'
}

function ledgerTagType(type: string) {
  const label = ledgerTypeLabel(type)
  if (label.includes('入库') || label === '释放预占') return 'success'
  if (label.includes('出库')) return 'warning'
  return 'info'
}

async function fetchInventory() {
  invLoading.value = true
  try {
    const params: Record<string, any> = {}
    if (filters.warehouse_id) params.warehouse_id = filters.warehouse_id
    if (filters.quality_status) params.quality_status = filters.quality_status
    if (filters.keyword) params.keyword = filters.keyword
    const res = await http.get('/inventory', { params })
    inventory.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取库存台账失败')
  } finally {
    invLoading.value = false
  }
}

async function fetchLedger() {
  ledgerLoading.value = true
  try {
    const params: Record<string, any> = {}
    if (ledgerFilters.warehouse_id) params.warehouse_id = ledgerFilters.warehouse_id
    if (ledgerFilters.type) params.type = ledgerFilters.type
    const res = await http.get('/stock-ledger', { params })
    ledger.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取出入库流水失败')
  } finally {
    ledgerLoading.value = false
  }
}

async function fetchWarehouses() {
  try {
    const res = await http.get('/warehouses')
    warehouses.value = listOf(res.data)
  } catch {
    warehouses.value = []
  }
}

const adjustVisible = ref(false)
const adjusting = ref(false)
const currentRow = ref<any>(null)
const adjustForm = reactive({ delta: 0, reason: '', adjust_type: 'CORRECTION' })

function openAdjust(row: any) {
  currentRow.value = row
  Object.assign(adjustForm, { delta: 0, reason: '', adjust_type: 'CORRECTION' })
  adjustVisible.value = true
}

async function submitAdjust() {
  if (!adjustForm.delta) {
    ElMessage.warning('调整数量不能为 0')
    return
  }
  if (!adjustForm.reason.trim()) {
    ElMessage.warning('请填写调整原因')
    return
  }
  adjusting.value = true
  try {
    await http.post(`/inventory/${currentRow.value.id}/adjust`, {
      delta: Number(adjustForm.delta),
      reason: adjustForm.reason,
      adjust_type: adjustForm.adjust_type,
    })
    ElMessage.success('库存调整已提交并记录流水')
    adjustVisible.value = false
    fetchInventory()
  } catch (err: any) {
    if (err?.response?.status === 403) toastError(err, '仅仓库主管或管理员可执行库存调整')
    else toastError(err, '库存调整失败')
  } finally {
    adjusting.value = false
  }
}

onMounted(() => {
  fetchWarehouses()
  fetchInventory()
  if (tab.value === 'ledger') fetchLedger()
})
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.compact-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.mini-stat { background: #f6faf9; border: 1px solid rgba(23, 107, 99, 0.1); border-radius: 14px; padding: 12px 16px; display: flex; justify-content: space-between; align-items: center; }
.mini-stat span { color: #687b82; font-size: 13px; }
.mini-stat strong { font-size: 20px; color: #142a33; }
.ml-tag { margin-left: 4px; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
</style>
