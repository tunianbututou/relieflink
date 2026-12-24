<template>
  <div>
    <div class="page-head">
      <div>
        <h2>出库调拨与终端签收</h2>
        <p>按“预占 / 草稿 → 确认出库 → 终端签收”闭环执行，待确认预占可取消释放库存；确认出库后正式扣减库内可用库存。</p>
      </div>
      <div class="flex-center gap-12 flex-wrap">
        <el-button round :icon="Refresh" :loading="loading" @click="loadAll">刷新</el-button>
        <el-button type="primary" round @click="openCreate"><el-icon class="mr-4"><Plus /></el-icon>新建出库调拨单</el-button>
      </div>
    </div>

    <div class="flow-strip mb-20">
      <div class="flow-step" :class="{ active: true }">
        <span class="step-no">1</span>
        <div><strong>创建预占 / 草稿</strong><small>锁定可用库存，生成待确认单据</small></div>
      </div>
      <el-icon class="flow-arrow"><ArrowRight /></el-icon>
      <div class="flow-step">
        <span class="step-no">2</span>
        <div><strong>确认出库过账</strong><small>仅指定责任人可过账扣减库存</small></div>
      </div>
      <el-icon class="flow-arrow"><ArrowRight /></el-icon>
      <div class="flow-step">
        <span class="step-no">3</span>
        <div><strong>终端签收</strong><small>需求现场接收确认，完成闭环</small></div>
      </div>
    </div>

    <div class="panel">
      <div class="filter-bar mb-16">
        <el-radio-group v-model="statusFilter">
          <el-radio-button value="">全部</el-radio-button>
          <el-radio-button value="PENDING_CONFIRM">已预占 · 待确认</el-radio-button>
          <el-radio-button value="SHIPPED">已出库在途</el-radio-button>
          <el-radio-button value="SIGNED">已签收</el-radio-button>
          <el-radio-button value="CANCELLED">已取消</el-radio-button>
        </el-radio-group>
        <el-select v-model="warehouseFilter" clearable placeholder="全部仓库" style="width: 210px">
          <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
        </el-select>
      </div>

      <el-table v-loading="loading" :data="filteredList" row-key="id" style="width: 100%">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-inner">
              <span v-for="(it, i) in row.items || []" :key="i" class="pill pill-green mr-8 mb-4">
                {{ it.item_name }} × {{ fmtNum(it.qty) }}{{ it.unit || '' }}
              </span>
              <p v-if="row.notes" class="text-muted fs-13 mt-8 m-0">备注：{{ row.notes }}</p>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="出库单号" min-width="130">
          <template #default="{ row }"><strong>{{ row.code || `CK-${row.id}` }}</strong></template>
        </el-table-column>
        <el-table-column label="出库仓库" min-width="150">
          <template #default="{ row }">{{ row.warehouse_name || warehouseName(row.warehouse_id) }}</template>
        </el-table-column>
        <el-table-column label="目的地 / 关联需求" min-width="200">
          <template #default="{ row }">
            <div>{{ row.destination || '—' }}</div>
            <small v-if="demandTitle(row.demand_id)" class="text-muted">{{ demandTitle(row.demand_id) }}</small>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="145">
          <template #default="{ row }"><StatusTag :status="row.status" kind="outbound" /></template>
        </el-table-column>
        <el-table-column label="物资概要" min-width="180">
          <template #default="{ row }">{{ itemsSummary(row.items) }}</template>
        </el-table-column>
        <el-table-column label="费用承担" width="130">
          <template #default="{ row }">{{ costBearerLabel(row.cost_bearer) }}</template>
        </el-table-column>
        <el-table-column label="经办信息" min-width="180">
          <template #default="{ row }">
            <div class="fs-12">创建：{{ row.created_by_name || '—' }}</div>
            <div class="fs-12 text-muted">确认：{{ row.confirmed_by_name || row.confirmed_by || '—' }}</div>
            <div class="fs-12 text-muted">{{ fmtTime(row.created_at) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="240" fixed="right">
          <template #default="{ row }">
            <template v-if="row.status === 'PENDING_CONFIRM' || row.status === 'DRAFT'">
              <el-button size="small" type="primary" round :loading="actingId === row.id" @click="confirmOutbound(row)">确认出库</el-button>
              <el-button size="small" type="danger" link round :loading="actingId === row.id" @click="cancelOutbound(row)">取消预占</el-button>
              <div class="fs-11 text-muted mt-4">仅指定责任人可确认过账；取消后释放预占</div>
            </template>
            <template v-else-if="row.status === 'SHIPPED'">
              <el-button size="small" class="btn-orange" type="primary" round :loading="actingId === row.id" @click="signOutbound(row)">终端签收</el-button>
            </template>
            <span v-else-if="row.status === 'SIGNED'" class="text-green fs-12">✓ 已送达签收</span>
            <span v-else-if="row.status === 'CANCELLED'" class="text-muted fs-12">已取消 · 预占已释放</span>
            <span v-else class="text-muted fs-12">{{ row.status }}</span>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无出库单据" /></template>
      </el-table>
    </div>

    <el-dialog v-model="createVisible" title="新建出库调拨单（预占库存）" width="820px" destroy-on-close>
      <el-form label-position="top">
        <div class="grid-2">
          <el-form-item label="出库仓库" required>
            <el-select v-model="form.warehouse_id" class="w-full" placeholder="选择出库仓库" @change="onWarehouseChange">
              <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="关联需求（可选）">
            <el-select v-model="form.demand_id" filterable clearable class="w-full" placeholder="关联需求以联动接收方" @change="onDemandChange">
              <el-option v-for="d in demands" :key="d.id" :label="d.title" :value="d.id" />
            </el-select>
          </el-form-item>
        </div>
        <div class="grid-2">
          <el-form-item label="送达目的地" required>
            <el-input v-model="form.destination" placeholder="如：XX 镇临时安置点 / 县人民医院" />
          </el-form-item>
          <el-form-item label="物流费用承担方式">
            <el-input v-model="form.cost_bearer" placeholder="捐赠方承担 / 需求方承担 / 双方协商承担" />
          </el-form-item>
        </div>

        <div class="items-panel">
          <div class="flex-between mb-12">
            <strong>出库物资明细</strong>
            <el-button size="small" type="primary" plain round @click="addItem">添加物资行</el-button>
          </div>
          <div v-for="(row, idx) in form.items" :key="idx" class="out-item-row">
            <div class="item-row-main">
              <el-select
                v-model="row.item_name"
                filterable
                allow-create
                default-first-option
                placeholder="选择仓内库存或输入名称"
                style="flex: 2; min-width: 180px"
                @change="(val: string) => onPickStock(val, row)"
              >
                <el-option
                  v-for="inv in warehouseStock"
                  :key="inv.id"
                  :label="`${inv.item_name}（可用 ${inv.available_qty ?? inv.quantity} ${inv.unit || ''}）`"
                  :value="inv.item_name"
                />
              </el-select>
              <el-input-number v-model="row.qty" :min="1" placeholder="数量" style="width: 150px" />
              <el-input v-model="row.unit" placeholder="单位" style="width: 90px" />
              <el-button link type="danger" :disabled="form.items.length <= 1" @click="form.items.splice(idx, 1)">移除</el-button>
            </div>
            <div v-if="stockHint(row)" class="fs-12 text-muted mt-4">{{ stockHint(row) }}</div>
          </div>
        </div>

        <el-form-item label="出库备注" class="mt-12">
          <el-input v-model="form.notes" type="textarea" :rows="2" placeholder="车辆调度、装卸要求、交接联系人等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">创建出库预占单</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Plus, ArrowRight } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import StatusTag from '../../components/StatusTag.vue'
import { costBearerLabel, fmtNum, fmtTime } from '../../utils/format'

const loading = ref(false)
const list = ref<any[]>([])
const warehouses = ref<any[]>([])
const demands = ref<any[]>([])
const inventory = ref<any[]>([])
const statusFilter = ref('')
const warehouseFilter = ref<any>(null)
const actingId = ref<any>(null)
const createVisible = ref(false)
const saving = ref(false)

const newItem = () => ({ item_name: '', qty: 1, unit: '件' })
const form = reactive<any>({ warehouse_id: null, demand_id: null, destination: '', cost_bearer: '捐赠方承担', notes: '', items: [newItem()] })

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const filteredList = computed(() => {
  return list.value.filter((row) => {
    if (statusFilter.value) {
      if (statusFilter.value === 'PENDING_CONFIRM' && !(row.status === 'PENDING_CONFIRM' || row.status === 'DRAFT')) return false
      if (statusFilter.value !== 'PENDING_CONFIRM' && row.status !== statusFilter.value) return false
    }
    if (warehouseFilter.value && String(row.warehouse_id) !== String(warehouseFilter.value)) return false
    return true
  })
})

const warehouseStock = computed(() => {
  if (!form.warehouse_id) return inventory.value
  return inventory.value.filter((i) => String(i.warehouse_id) === String(form.warehouse_id) && (!i.quality_status || i.quality_status === 'QUALIFIED'))
})

function warehouseName(id: any) {
  return warehouses.value.find((w) => String(w.id) === String(id))?.name || `仓库 #${id}`
}
function demandTitle(id: any) {
  if (!id) return ''
  return demands.value.find((d) => String(d.id) === String(id))?.title || `需求 #${id}`
}
function itemsSummary(items: any) {
  if (!Array.isArray(items) || !items.length) return '—'
  return items.map((it) => `${it.item_name}×${fmtNum(it.qty)}`).join('、')
}

function openCreate() {
  Object.assign(form, { warehouse_id: warehouses.value[0]?.id || null, demand_id: null, destination: '', cost_bearer: '捐赠方承担', notes: '', items: [newItem()] })
  createVisible.value = true
}

function onWarehouseChange() {
  form.items = [newItem()]
}

function onDemandChange(id: any) {
  if (!id) return
  const d = demands.value.find((item) => String(item.id) === String(id))
  if (d) {
    if (!form.destination) form.destination = d.address || d.region || d.title
    const items = d.items || d.materials || []
    if (Array.isArray(items) && items.length && form.items.length === 1 && !form.items[0].item_name) {
      form.items = items.map((it: any) => ({ item_name: it.item_name || it.name || '', qty: Number(it.remaining_qty || it.approved_qty || it.qty || 1), unit: it.unit || '件' }))
    }
  }
}

function addItem() {
  form.items.push(newItem())
}

function findStockRow(itemName: string) {
  return warehouseStock.value.find((s) => s.item_name === itemName)
}

function onPickStock(val: string, row: any) {
  const stock = findStockRow(val)
  if (stock) row.unit = stock.unit || '件'
}

function stockHint(row: any) {
  const stock = findStockRow(row.item_name)
  if (!stock) return form.warehouse_id ? '' : '请先选择出库仓库以匹配在库物资'
  const avail = Number(stock.available_qty ?? (Number(stock.quantity || 0) - Number(stock.reserved_qty || 0)))
  return `当前可用库存：${avail} ${stock.unit || ''}${Number(row.qty) > avail ? ' · 注意：填写数量超过当前可用量' : ''}`
}

async function submitCreate() {
  if (!form.warehouse_id) {
    ElMessage.warning('请选择出库仓库')
    return
  }
  if (!form.destination.trim()) {
    ElMessage.warning('请填写送达目的地')
    return
  }
  const validItems = form.items.filter((it: any) => it.item_name && Number(it.qty) > 0)
  if (!validItems.length) {
    ElMessage.warning('请至少添加一项有效物资')
    return
  }
  saving.value = true
  try {
    await http.post('/warehouse/outbound', {
      warehouse_id: form.warehouse_id,
      demand_id: form.demand_id || undefined,
      destination: form.destination,
      items: validItems.map((it: any) => ({ item_name: it.item_name, qty: Number(it.qty), unit: it.unit || '件' })),
      notes: form.notes,
      cost_bearer: form.cost_bearer,
    })
    ElMessage.success('出库预占单已创建，待责任人确认过账')
    createVisible.value = false
    loadAll()
  } catch (err) {
    toastError(err, '创建出库单失败')
  } finally {
    saving.value = false
  }
}

async function confirmOutbound(row: any) {
  try {
    await ElMessageBox.confirm('仅指定责任人可过账：确认后将正式扣减库存并转为发运状态，是否继续？', '确认出库过账', { type: 'warning', confirmButtonText: '确认出库' })
  } catch {
    return
  }
  actingId.value = row.id
  try {
    await http.post(`/warehouse/outbound/${row.id}/confirm`)
    ElMessage.success('出库已确认，库存已扣减')
    loadAll()
  } catch (err: any) {
    if (err?.response?.status === 403) toastError(err, '仅指定责任人可过账：确认出库并扣减库存')
    else toastError(err, '确认出库失败')
  } finally {
    actingId.value = null
  }
}

async function cancelOutbound(row: any) {
  try {
    await ElMessageBox.confirm(`确认取消出库单 ${row.code || row.id}？取消后该单预占的库存将立即释放回可用库存，单据不可再过账。`, '取消并释放预占', { type: 'warning', confirmButtonText: '确认取消并释放', cancelButtonText: '保留预占' })
  } catch {
    return
  }
  actingId.value = row.id
  try {
    await http.post(`/warehouse/outbound/${row.id}/cancel`, {})
    ElMessage.success('出库单已取消，预占库存已释放')
    loadAll()
  } catch (err: any) {
    if (err?.response?.status === 403) toastError(err, '仅仓储责任人可取消出库预占单')
    else toastError(err, '取消出库单失败')
  } finally {
    actingId.value = null
  }
}

async function signOutbound(row: any) {
  try {
    await ElMessageBox.confirm(`确认目的地「${row.destination}」已接收全部出库物资？签收后完成出库闭环。`, '终端签收确认', { type: 'info', confirmButtonText: '确认签收' })
  } catch {
    return
  }
  actingId.value = row.id
  try {
    await http.post(`/warehouse/outbound/${row.id}/sign`)
    ElMessage.success('终端签收已登记')
    loadAll()
  } catch (err) {
    toastError(err, '签收登记失败')
  } finally {
    actingId.value = null
  }
}

async function loadAll() {
  loading.value = true
  const results = await Promise.allSettled([
    http.get('/warehouse/outbound'),
    http.get('/warehouses'),
    http.get('/demands', { params: { page_size: 100 } }),
    http.get('/inventory'),
  ])
  if (results[0].status === 'fulfilled') list.value = listOf(results[0].value.data)
  if (results[1].status === 'fulfilled') warehouses.value = listOf(results[1].value.data)
  if (results[2].status === 'fulfilled') demands.value = listOf(results[2].value.data)
  if (results[3].status === 'fulfilled') inventory.value = listOf(results[3].value.data)
  if (results[0].status === 'rejected') toastError((results[0] as PromiseRejectedResult).reason, '加载出库单据失败')
  loading.value = false
}

onMounted(loadAll)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.flow-strip { display: flex; align-items: center; gap: 16px; background: #fff; border-radius: 20px; padding: 16px 22px; border: 1px solid rgba(20, 42, 51, 0.06); box-shadow: 0 8px 24px -16px rgba(20, 42, 51, 0.12); flex-wrap: wrap; }
.flow-step { display: flex; align-items: center; gap: 12px; flex: 1; min-width: 220px; }
.step-no { width: 34px; height: 34px; border-radius: 50%; background: #176b63; color: #fff; display: flex; align-items: center; justify-content: center; font-weight: 800; flex-shrink: 0; }
.flow-step strong { display: block; font-size: 14px; color: #142a33; }
.flow-step small { font-size: 12px; color: #75868d; }
.flow-arrow { color: #9db4b2; font-size: 20px; }
.expand-inner { padding: 12px 24px; background: #f8fafa; border-radius: 10px; }
.items-panel { background: #f7f9f9; padding: 14px 16px; border-radius: 14px; }
.out-item-row { background: #fff; padding: 10px 12px; border-radius: 12px; margin-bottom: 8px; border: 1px solid rgba(20, 42, 51, 0.07); }
.item-row-main { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.fs-11 { font-size: 11px; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.mt-4 { margin-top: 4px; }
.mt-8 { margin-top: 8px; }
.mt-12 { margin-top: 12px; }
.mr-8 { margin-right: 8px; }
.mr-4 { margin-right: 4px; }
.m-0 { margin: 0; }
</style>
