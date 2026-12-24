<template>
  <div>
    <div class="page-head">
      <div>
        <h2>物流调度与异常处置</h2>
        <p>跟踪每一张运单的节点轨迹、签收凭证与异常工单，确保在途物资透明可溯。</p>
      </div>
      <div class="flex-center gap-12 flex-wrap">
        <el-button round :icon="Refresh" :loading="loading" @click="loadAll">刷新数据</el-button>
      </div>
    </div>

    <ExportPanel compact default-type="logistics" class="mb-20" />

    <div class="kpi-grid">
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">运单总数</span><span class="stat-icon"><Van /></span></div>
        <div class="stat-value num">{{ shipments.length }}<small>单</small></div>
        <div class="stat-foot">当前可见运单汇总</div>
      </div>
      <div class="stat-card accent-orange">
        <div class="stat-card-top"><span class="stat-label">在途运输中</span><span class="stat-icon orange"><Position /></span></div>
        <div class="stat-value num text-orange">{{ statusCount('IN_TRANSIT') }}<small>单</small></div>
        <div class="stat-foot">含发往集散点与直送现场</div>
      </div>
      <div class="stat-card accent-dark">
        <div class="stat-card-top"><span class="stat-label">异常 / 退运</span><span class="stat-icon"><WarningFilled /></span></div>
        <div class="stat-value num">{{ exceptionShipments }}<small>单</small></div>
        <div class="stat-foot">需尽快协调承运与现场</div>
      </div>
      <div class="stat-card">
        <div class="stat-card-top"><span class="stat-label">已签收运单</span><span class="stat-icon blue"><CircleCheckFilled /></span></div>
        <div class="stat-value num">{{ statusCount('SIGNED') }}<small>单</small></div>
        <div class="stat-foot">未处理异常工单 {{ pendingExceptions }} 条</div>
      </div>
    </div>

    <div class="panel mt-20">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="运单调度与轨迹" name="shipments">
          <div class="filter-bar mb-16">
            <el-input v-model="filters.keyword" placeholder="搜索运单号 / 承运商 / 捐赠方 / 目的地" clearable style="width: 280px" :prefix-icon="Search" @change="fetchShipments" />
            <el-select v-model="filters.status" clearable placeholder="全部运单状态" style="width: 170px" @change="fetchShipments">
              <el-option label="运输中" value="IN_TRANSIT" />
              <el-option label="已到集散点" value="ARRIVED" />
              <el-option label="已签收" value="SIGNED" />
              <el-option label="异常中" value="EXCEPTION" />
              <el-option label="退运中" value="RETURNING" />
            </el-select>
            <el-select v-model="filters.demand_id" clearable filterable placeholder="按关联需求筛选" style="width: 260px" @change="fetchShipments">
              <el-option v-for="d in demands" :key="d.id" :label="d.title" :value="d.id" />
            </el-select>
            <el-button type="primary" round @click="fetchShipments">查询</el-button>
            <el-button link @click="resetFilters">重置</el-button>
          </div>

          <el-table v-loading="loading" :data="shipments" row-key="id" style="width: 100%">
            <el-table-column type="expand">
              <template #default="{ row }">
                <div class="expand-box">
                  <strong class="fs-13">物资明细</strong>
                  <div class="flex flex-wrap gap-8 mt-8">
                    <span v-for="(it, i) in row.items || []" :key="i" class="pill pill-green">
                      {{ it.item_name }} × {{ fmtNum(it.qty) }}{{ it.unit || '' }}
                    </span>
                    <span v-if="!(row.items || []).length" class="text-muted fs-12">暂无明细</span>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="tracking_no" label="运单号" min-width="150">
              <template #default="{ row }"><strong class="num">{{ row.tracking_no }}</strong></template>
            </el-table-column>
            <el-table-column label="承运 / 捐赠方" min-width="150">
              <template #default="{ row }">
                <div>{{ row.carrier || '—' }}</div>
                <small class="text-muted">{{ row.donor_name || row.donor || '匿名捐赠' }}</small>
              </template>
            </el-table-column>
            <el-table-column label="路线（始发 → 目的地）" min-width="210">
              <template #default="{ row }">
                <div class="route-cell">{{ row.origin || '—' }} <span class="text-green">→</span> {{ row.destination || row.demand_title || '—' }}</div>
                <small v-if="row.demand_title" class="text-muted">{{ row.demand_title }}</small>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="120">
              <template #default="{ row }">
                <StatusTag :status="row.status" kind="shipment" />
                <el-tag v-if="row.has_exception" type="danger" size="small" effect="plain" class="mt-4" style="display: table">含异常</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="发运 / 签收 / 入库" min-width="140">
              <template #default="{ row }">
                <span class="num">{{ fmtNum(row.total_qty) }}</span> /
                <span class="num text-green">{{ fmtNum(row.received_qty) }}</span> /
                <span class="num">{{ fmtNum(row.inbound_qty) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="当前位置 / ETA" min-width="170">
              <template #default="{ row }">
                <div>{{ row.current_location || '待更新' }}</div>
                <small class="text-muted">ETA {{ row.eta ? fmtTime(row.eta) : '—' }}</small>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="230" fixed="right">
              <template #default="{ row }">
                <el-button size="small" type="primary" plain round @click="openTrack(row)">轨迹 / 更新节点</el-button>
                <el-button size="small" type="danger" plain round :disabled="row.status === 'SIGNED'" :title="row.status === 'SIGNED' ? '已签收运单不可再上报在途异常' : ''" @click="openException(row)">上报异常</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无符合条件的运单" /></template>
          </el-table>
        </el-tab-pane>

        <el-tab-pane name="exceptions">
          <template #label>
            异常工单 <el-badge v-if="pendingExceptions" :value="pendingExceptions" type="danger" class="ml-4" />
          </template>
          <el-table v-loading="exceptionsLoading" :data="exceptions" style="width: 100%">
            <el-table-column prop="id" label="编号" width="80" />
            <el-table-column label="关联运单" min-width="150">
              <template #default="{ row }">{{ row.tracking_no || row.shipment_tracking_no || `运单 #${row.shipment_id}` }}</template>
            </el-table-column>
            <el-table-column prop="type" label="异常类型" width="130">
              <template #default="{ row }"><el-tag type="danger" effect="plain" round>{{ exceptionTypeLabel(row.type) }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="qty" label="涉及数量" width="100">
              <template #default="{ row }">{{ fmtNum(row.qty) }}</template>
            </el-table-column>
            <el-table-column prop="description" label="异常描述" min-width="220" show-overflow-tooltip />
            <el-table-column label="状态" width="110">
              <template #default="{ row }">
                <el-tag :type="row.status === 'RESOLVED' || row.resolved_at ? 'success' : 'warning'" round size="small">
                  {{ row.status === 'RESOLVED' || row.resolved_at ? '已处理' : '待处理' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="resolution" label="处理结果" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">{{ row.resolution || '—' }}</template>
            </el-table-column>
            <el-table-column label="上报时间" width="160">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button v-if="!(row.status === 'RESOLVED' || row.resolved_at)" size="small" type="warning" round @click="openResolve(row)">处理异常</el-button>
                <span v-else class="text-muted fs-12">已闭环</span>
              </template>
            </el-table-column>
            <template #empty><el-empty description="当前暂无物流异常工单" /></template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-drawer v-model="trackDrawer" title="运单轨迹与节点更新" size="720px" destroy-on-close>
      <template v-if="currentShipment">
        <div class="flex-between mb-12">
          <strong>运单号 {{ currentShipment.tracking_no }}</strong>
          <StatusTag :status="currentShipment.status" kind="shipment" />
        </div>
        <ShipmentTimeline :shipment="currentShipment" />

        <el-divider content-position="left">更新物流节点</el-divider>
        <el-form label-position="top" @submit.prevent>
          <div class="grid-2">
            <el-form-item label="节点类型">
              <el-select v-model="nodeForm.node_type" class="w-full" @change="onNodeTypeChange">
                <el-option label="运输中转" value="transit" />
                <el-option label="到达集散点" value="arrived" />
                <el-option label="末端派送中" value="delivering" />
                <el-option label="完成签收" value="signed" />
                <el-option label="物流异常" value="exception" />
              </el-select>
            </el-form-item>
            <el-form-item label="当前位置">
              <el-input v-model="nodeForm.location" placeholder="如：XX 省救灾物资集散中心" />
            </el-form-item>
          </div>
          <el-form-item label="节点标题">
            <el-input v-model="nodeForm.title" placeholder="简要描述节点动作" />
          </el-form-item>
          <el-form-item label="详细说明">
            <el-input v-model="nodeForm.description" type="textarea" :rows="3" placeholder="补充交接人、车牌、验收情况等信息" />
          </el-form-item>
          <el-alert v-if="nodeForm.node_type === 'signed'" type="success" :closable="false" show-icon class="mb-12" title="签收节点提交后将同步运单签收状态与实物到位口径" />
          <div class="flex-between">
            <span class="text-muted fs-12">节点信息将实时同步至公众物流查询与公示看板</span>
            <el-button type="primary" :loading="savingNode" @click="submitNode">提交节点</el-button>
          </div>
        </el-form>
      </template>
    </el-drawer>

    <el-dialog v-model="exceptionDialog" title="上报物流异常" width="520px">
      <el-form label-position="top">
        <el-form-item label="异常类型" required>
          <el-select v-model="exceptionForm.type" class="w-full">
            <el-option label="运输破损" value="DAMAGED" />
            <el-option label="物资短缺 / 数量不符" value="SHORTAGE" />
            <el-option label="车辆滞留 / 超时未到" value="DELAY" />
            <el-option label="地址无法送达" value="UNDELIVERABLE" />
            <el-option label="质量抽检不合格" value="QUALITY" />
            <el-option label="其他异常" value="OTHER" />
          </el-select>
        </el-form-item>
        <el-form-item label="涉及数量">
          <el-input-number v-model="exceptionForm.qty" :min="0.1" :max="currentShipment?.total_qty || undefined" class="w-full" />
        </el-form-item>
        <el-form-item label="情况说明" required>
          <el-input v-model="exceptionForm.description" type="textarea" :rows="4" placeholder="请说明异常发生环节、现场照片或凭证情况、当前物资存放位置" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="exceptionDialog = false">取消</el-button>
        <el-button type="danger" :loading="savingException" @click="submitException">确认上报</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="resolveDialog" title="处理异常工单" width="520px">
      <p class="mt-0 text-muted">工单 #{{ currentException?.id }} · {{ exceptionTypeLabel(currentException?.type) }}</p>
      <el-input v-model="resolveText" type="textarea" :rows="4" placeholder="请填写处理方案与结果，例如：破损物资已隔离，差额由公益仓补发，补发运单号 SF..." />
      <template #footer>
        <el-button @click="resolveDialog = false">取消</el-button>
        <el-button type="primary" :loading="resolving" @click="submitResolve">确认闭环</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Search, Van, Position, WarningFilled, CircleCheckFilled } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import StatusTag from '../../components/StatusTag.vue'
import ShipmentTimeline from '../../components/ShipmentTimeline.vue'
import ExportPanel from '../../components/ExportPanel.vue'
import { fmtNum, fmtTime, nodeTypeLabel } from '../../utils/format'

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const activeTab = ref('shipments')
const loading = ref(false)
const exceptionsLoading = ref(false)
const shipments = ref<any[]>([])
const exceptions = ref<any[]>([])
const demands = ref<any[]>([])

const filters = reactive<{ keyword: string; status: string; demand_id: any }>({ keyword: '', status: '', demand_id: null })

const statusCount = (s: string) => shipments.value.filter((item) => item.status === s).length
const exceptionShipments = computed(() => shipments.value.filter((s) => s.status === 'EXCEPTION' || s.status === 'RETURNING' || s.has_exception).length)
const pendingExceptions = computed(() => exceptions.value.filter((e) => !(e.status === 'RESOLVED' || e.resolved_at)).length)

async function fetchShipments() {
  loading.value = true
  try {
    const params: Record<string, any> = {}
    if (filters.keyword) params.keyword = filters.keyword
    if (filters.status) params.status = filters.status
    if (filters.demand_id) params.demand_id = filters.demand_id
    const res = await http.get('/shipments', { params })
    shipments.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取运单列表失败')
  } finally {
    loading.value = false
  }
}

async function fetchExceptions() {
  exceptionsLoading.value = true
  try {
    const res = await http.get('/exceptions')
    exceptions.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取异常工单失败')
  } finally {
    exceptionsLoading.value = false
  }
}

async function fetchDemands() {
  try {
    const res = await http.get('/demands', { params: { page_size: 100 } })
    demands.value = listOf(res.data)
  } catch {
    demands.value = []
  }
}

function loadAll() {
  fetchShipments()
  fetchExceptions()
}

function resetFilters() {
  Object.assign(filters, { keyword: '', status: '', demand_id: null })
  fetchShipments()
}

const trackDrawer = ref(false)
const currentShipment = ref<any>(null)
const savingNode = ref(false)
const nodeForm = reactive({ node_type: 'transit', location: '', title: '', description: '' })

function onNodeTypeChange(type: string) {
  if (!nodeForm.title) nodeForm.title = `${nodeTypeLabel(type)}更新`
}

function openTrack(row: any) {
  currentShipment.value = row
  Object.assign(nodeForm, { node_type: 'transit', location: row.current_location || '', title: '', description: '' })
  trackDrawer.value = true
}

async function submitNode() {
  if (!currentShipment.value) return
  if (nodeForm.node_type === 'signed') {
    try {
      await ElMessageBox.confirm('确认提交“签收”节点？该操作将标记运单完成签收并计入实物到位数据。', '签收确认', { type: 'warning', confirmButtonText: '确认签收' })
    } catch {
      return
    }
  }
  savingNode.value = true
  try {
    const res = await http.post(`/shipments/${currentShipment.value.id}/nodes`, {
      location: nodeForm.location,
      title: nodeForm.title || nodeTypeLabel(nodeForm.node_type),
      description: nodeForm.description,
      node_type: nodeForm.node_type,
    })
    ElMessage.success(nodeForm.node_type === 'signed' ? '签收节点已提交' : '物流节点已更新')
    if (res.data && typeof res.data === 'object' && res.data.id) {
      currentShipment.value = res.data
      const idx = shipments.value.findIndex((s) => s.id === res.data.id)
      if (idx >= 0) shipments.value[idx] = res.data
    } else {
      await fetchShipments()
      const updated = shipments.value.find((s) => s.id === currentShipment.value.id)
      if (updated) currentShipment.value = updated
    }
    nodeForm.title = ''
    nodeForm.description = ''
    if (nodeForm.node_type === 'signed') trackDrawer.value = false
  } catch (err) {
    toastError(err, '节点更新失败')
  } finally {
    savingNode.value = false
  }
}

const exceptionDialog = ref(false)
const savingException = ref(false)
const exceptionForm = reactive({ type: 'DAMAGED', qty: 1, description: '' })

function openException(row: any) {
  currentShipment.value = row
  Object.assign(exceptionForm, { type: 'DAMAGED', qty: 1, description: '' })
  exceptionDialog.value = true
}

async function submitException() {
  if (!currentShipment.value) return
  if (!exceptionForm.description.trim()) {
    ElMessage.warning('请填写异常说明')
    return
  }
  savingException.value = true
  try {
    await http.post(`/shipments/${currentShipment.value.id}/exceptions`, {
      type: exceptionForm.type,
      qty: Number(exceptionForm.qty),
      description: exceptionForm.description,
    })
    ElMessage.success('异常已上报，已通知相关协同方')
    exceptionDialog.value = false
    loadAll()
  } catch (err) {
    toastError(err, '异常上报失败')
  } finally {
    savingException.value = false
  }
}

const resolveDialog = ref(false)
const resolving = ref(false)
const currentException = ref<any>(null)
const resolveText = ref('')

function openResolve(row: any) {
  currentException.value = row
  resolveText.value = ''
  resolveDialog.value = true
}

async function submitResolve() {
  if (!resolveText.value.trim()) {
    ElMessage.warning('请填写处理结果说明')
    return
  }
  resolving.value = true
  try {
    await http.post(`/exceptions/${currentException.value.id}/resolve`, { resolution: resolveText.value })
    ElMessage.success('异常工单已闭环')
    resolveDialog.value = false
    loadAll()
  } catch (err) {
    toastError(err, '异常处理失败')
  } finally {
    resolving.value = false
  }
}

function exceptionTypeLabel(type: string) {
  const map: Record<string, string> = {
    DAMAGED: '运输破损',
    SHORTAGE: '数量短缺',
    DELAY: '运输延误',
    UNDELIVERABLE: '无法送达',
    QUALITY: '质量异常',
    OTHER: '其他异常',
  }
  return map[type] || type || '异常'
}

onMounted(() => {
  loadAll()
  fetchDemands()
})
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.compact-export { margin: 0; }
.expand-box { padding: 12px 24px; background: #f8fbfa; border-radius: 12px; margin: 4px 12px; }
.route-cell { font-size: 13px; color: #223d45; font-weight: 600; }
.fs-13 { font-size: 13px; }
.fs-12 { font-size: 12px; }
.mt-4 { margin-top: 4px; }
.mt-8 { margin-top: 8px; }
.mb-12 { margin-bottom: 12px; }
.mb-16 { margin-bottom: 16px; }
.mt-0 { margin-top: 0; }
.mr-4 { margin-right: 4px; }
.ml-4 { margin-left: 4px; }
</style>
