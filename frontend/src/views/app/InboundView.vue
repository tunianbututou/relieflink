<template>
  <div>
    <div class="page-head">
      <div>
        <h2>入库管理与清点确认</h2>
        <p>管理到货预报与志愿者清点草稿。单据保存仅代表预报/清点记录，<strong>责任人确认后才会计入实物库存</strong>。</p>
      </div>
      <div class="flex-center gap-12 flex-wrap">
        <el-button round :icon="Refresh" :loading="loading" @click="fetchList">刷新</el-button>
        <el-button type="primary" round @click="visible = true"><el-icon class="mr-4"><Plus /></el-icon>新建入库 / 清点草稿</el-button>
      </div>
    </div>

    <div class="notice-strip warning mb-20">
      <el-icon color="#e9783d" size="20" class="shrink-0"><Lock /></el-icon>
      <div>
        <strong>过账权责说明：仅指定责任人可过账</strong>
        <p class="m-0 mt-4">普通仓库协管、志愿者或代报人员可创建清点草稿，但不能执行“确认入库”。点击确认后系统将校验当前账号是否为该仓库指定责任人，非责任人操作将被拒绝并记录审计日志。</p>
      </div>
    </div>

    <div class="kpi-grid mb-20">
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">全部入库单</span><span class="stat-icon blue"><DocumentCopy /></span></div>
        <div class="stat-value num">{{ list.length }}<small>单</small></div>
        <div class="stat-foot">含预报与已完成单据</div>
      </div>
      <div class="stat-card accent-orange">
        <div class="stat-card-top"><span class="stat-label">待责任人确认</span><span class="stat-icon orange"><Clock /></span></div>
        <div class="stat-value num text-orange">{{ pendingCount }}<small>单</small></div>
        <div class="stat-foot">尚未增加可用库存</div>
      </div>
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">已确认入库</span><span class="stat-icon"><CircleCheckFilled /></span></div>
        <div class="stat-value num">{{ confirmedCount }}<small>单</small></div>
        <div class="stat-foot">已过账实物库存</div>
      </div>
      <div class="stat-card accent-dark">
        <div class="stat-card-top"><span class="stat-label">累计入库实物量</span><span class="stat-icon"><Box /></span></div>
        <div class="stat-value num">{{ fmtNum(confirmedQty) }}<small>件/单位</small></div>
        <div class="stat-foot">仅统计已确认单据</div>
      </div>
    </div>

    <div class="panel">
      <div class="filter-bar mb-16">
        <el-radio-group v-model="statusFilter" @change="fetchList">
          <el-radio-button value="">全部状态</el-radio-button>
          <el-radio-button value="PENDING_CONFIRM">待确认</el-radio-button>
          <el-radio-button value="CONFIRMED">已入库</el-radio-button>
          <el-radio-button value="CANCELLED">已取消</el-radio-button>
        </el-radio-group>
        <el-select v-model="warehouseFilter" clearable placeholder="全部仓库" style="width: 220px" @change="fetchList">
          <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
        </el-select>
        <el-input v-model="keyword" placeholder="搜索单号 / 创建人 / 备注" clearable style="width: 230px" :prefix-icon="Search" @change="fetchList" />
      </div>

      <el-table v-loading="loading" :data="filteredList" row-key="id" style="width: 100%">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-inner">
              <el-table :data="row.items || []" size="small" border>
                <el-table-column prop="item_name" label="物资名称" min-width="130" />
                <el-table-column prop="qty" label="数量" width="90" />
                <el-table-column prop="unit" label="单位" width="80" />
                <el-table-column prop="batch_no" label="批次号" min-width="120">
                  <template #default="scope">{{ scope.row.batch_no || '—' }}</template>
                </el-table-column>
                <el-table-column prop="expiry_date" label="有效期至" width="120">
                  <template #default="scope">{{ scope.row.expiry_date || '—' }}</template>
                </el-table-column>
                <el-table-column prop="location_code" label="库位" width="110">
                  <template #default="scope">{{ scope.row.location_code || '—' }}</template>
                </el-table-column>
                <el-table-column label="质量状态" width="100">
                  <template #default="scope">
                    <StatusTag v-if="scope.row.quality_status" :status="scope.row.quality_status" kind="quality" />
                    <span v-else>合格</span>
                  </template>
                </el-table-column>
                <el-table-column prop="designation" label="指定用途 / 定向" min-width="130">
                  <template #default="scope">{{ scope.row.designation || '通用储备' }}</template>
                </el-table-column>
              </el-table>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="入库单号 / 仓库" min-width="200">
          <template #default="{ row }">
            <strong>{{ row.code || `RK-${row.id}` }}</strong>
            <div class="text-muted fs-12">{{ row.warehouse_name || warehouseName(row.warehouse_id) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="135">
          <template #default="{ row }"><StatusTag :status="row.status" kind="inbound" /></template>
        </el-table-column>
        <el-table-column label="创建 / 确认信息" min-width="200">
          <template #default="{ row }">
            <div class="fs-12">创建：{{ row.created_by_name || row.created_by || '—' }} <span class="text-muted">{{ fmtTime(row.created_at) }}</span></div>
            <div class="fs-12 mt-4">
              确认：{{ row.confirmed_by_name || row.confirmed_by || '待确认' }}
              <span v-if="row.confirmed_at" class="text-muted">{{ fmtTime(row.confirmed_at) }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="物资概要" min-width="180">
          <template #default="{ row }">{{ itemsSummary(row.items) }}</template>
        </el-table-column>
        <el-table-column prop="cost_bearer" label="费用承担" min-width="120">
          <template #default="{ row }">{{ costBearerLabel(row.cost_bearer) }}</template>
        </el-table-column>
        <el-table-column prop="notes" label="备注" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">{{ row.notes || '—' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'PENDING_CONFIRM' || row.status === 'DRAFT'">
              <el-tooltip content="仅指定责任人可过账，系统将校验权限" placement="top">
                <el-button size="small" type="primary" round :loading="confirmingId === row.id" @click="confirmInbound(row)">责任人确认入库（过账）</el-button>
              </el-tooltip>
              <div class="text-muted fs-11 mt-4 text-center">仅指定责任人可过账</div>
              <div class="mt-4">
                <el-button size="small" type="danger" link :loading="cancellingId === row.id" @click="cancelInbound(row)">取消草稿（释放运单）</el-button>
              </div>
            </template>
            <span v-else-if="row.status === 'CONFIRMED'" class="text-green fs-12">✓ 已过账入库</span>
            <span v-else class="text-muted fs-12">单据已取消</span>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无入库单据" /></template>
      </el-table>
    </div>

    <InboundFormDialog v-model="visible" @success="fetchList" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Plus, Search, Lock, DocumentCopy, Clock, CircleCheckFilled, Box } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import StatusTag from '../../components/StatusTag.vue'
import InboundFormDialog from '../../components/InboundFormDialog.vue'
import { costBearerLabel, fmtNum, fmtTime } from '../../utils/format'

const loading = ref(false)
const visible = ref(false)
const confirmingId = ref<any>(null)
const cancellingId = ref<any>(null)
const list = ref<any[]>([])
const warehouses = ref<any[]>([])
const statusFilter = ref('')
const warehouseFilter = ref<any>(null)
const keyword = ref('')

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const pendingCount = computed(() => list.value.filter((i) => i.status === 'PENDING_CONFIRM' || i.status === 'DRAFT').length)
const confirmedCount = computed(() => list.value.filter((i) => i.status === 'CONFIRMED').length)
const confirmedQty = computed(() =>
  list.value
    .filter((i) => i.status === 'CONFIRMED')
    .reduce((sum, row) => sum + (row.items || []).reduce((s: number, it: any) => s + Number(it.qty || 0), 0), 0),
)

const filteredList = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return list.value.filter((row) => {
    if (statusFilter.value && row.status !== statusFilter.value) return false
    if (warehouseFilter.value && String(row.warehouse_id) !== String(warehouseFilter.value)) return false
    if (!kw) return true
    const text = `${row.code || ''} ${row.id} ${row.created_by_name || ''} ${row.notes || ''} ${row.warehouse_name || ''}`.toLowerCase()
    return text.includes(kw)
  })
})

function warehouseName(id: any) {
  return warehouses.value.find((w) => String(w.id) === String(id))?.name || `仓库 #${id}`
}

function itemsSummary(items: any) {
  if (!Array.isArray(items) || !items.length) return '—'
  return items.map((it) => `${it.item_name}×${fmtNum(it.qty)}${it.unit || ''}`).join('、')
}

async function fetchList() {
  loading.value = true
  try {
    const res = await http.get('/warehouse/inbound')
    list.value = listOf(res.data)
  } catch (err) {
    toastError(err, '加载入库单据失败')
  } finally {
    loading.value = false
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

async function confirmInbound(row: any) {
  try {
    await ElMessageBox.confirm(
      `确认对入库单 ${row.code || row.id} 执行过账？过账后将正式增加仓库实物库存，且仅指定责任人可执行。`,
      '确认入库过账',
      { type: 'warning', confirmButtonText: '确认过账', cancelButtonText: '再核对一下' },
    )
  } catch {
    return
  }
  confirmingId.value = row.id
  try {
    await http.post(`/warehouse/inbound/${row.id}/confirm`)
    ElMessage.success('入库已确认过账，库存已更新')
    fetchList()
  } catch (err: any) {
    if (err?.response?.status === 403) {
      toastError(err, '当前账号不是该仓库指定责任人，仅指定责任人可过账')
    } else {
      toastError(err, '确认入库失败')
    }
  } finally {
    confirmingId.value = null
  }
}

async function cancelInbound(row: any) {
  try {
    await ElMessageBox.confirm(
      `确认取消入库草稿 ${row.code || row.id}？取消后不会增加库存，关联运单可重新创建入库单。`,
      '取消入库草稿',
      { type: 'warning', confirmButtonText: '确认取消草稿', cancelButtonText: '保留草稿' },
    )
  } catch {
    return
  }
  cancellingId.value = row.id
  try {
    await http.post(`/warehouse/inbound/${row.id}/cancel`, {})
    ElMessage.success('入库草稿已取消，关联运单可重新建单')
    fetchList()
  } catch (err: any) {
    if (err?.response?.status === 403) toastError(err, '仅仓储责任人可取消入库草稿')
    else toastError(err, '取消入库草稿失败')
  } finally {
    cancellingId.value = null
  }
}

onMounted(() => {
  fetchList()
  fetchWarehouses()
})
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.expand-inner { padding: 10px 20px; background: #f8fafa; }
.shrink-0 { flex-shrink: 0; }
.fs-11 { font-size: 11px; }
.fs-12 { font-size: 12px; }
.mt-4 { margin-top: 4px; }
.text-center { text-align: center; }
</style>
