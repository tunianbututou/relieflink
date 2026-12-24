<template>
  <div>
    <div class="page-head">
      <div>
        <h2>{{ isReviewerOnly ? '需求管理（审核视角）' : '我的需求管理' }}</h2>
        <p>发布、代报确认、变更申请与上下架管理。代报需求须归属方确认后方可正式提交。</p>
      </div>
      <div class="flex-center gap-10 flex-wrap">
        <el-button round :icon="Refresh" @click="fetchList">刷新</el-button>
        <el-button v-if="!isReviewerOnly" type="primary" round :icon="Plus" @click="createVisible = true">新建 / 代报需求</el-button>
      </div>
    </div>

    <div class="kpi-strip">
      <div><span>需求总数</span><strong class="num">{{ list.length }}</strong></div>
      <div><span>募集 / 履约中</span><strong class="num text-green">{{ countBy('PUBLISHED') }}</strong></div>
      <div><span>待审核 / 待批复</span><strong class="num text-orange">{{ countBy('PENDING_REVIEW') + countBy('PENDING_APPROVAL') }}</strong></div>
      <div><span>草稿 / 退回补正</span><strong class="num">{{ countBy('DRAFT') + countBy('RETURNED') }}</strong></div>
    </div>

    <div class="filter-bar mt-20 mb-16">
      <el-input v-model="keyword" clearable placeholder="搜索需求标题、编号或机构" style="width: 260px" :prefix-icon="Search" />
      <el-select v-model="status" clearable placeholder="全部状态" style="width: 170px">
        <el-option v-for="(meta, key) in demandStatuses" :key="key" :label="meta.label" :value="key" />
      </el-select>
      <el-checkbox v-model="proxyOnly">仅看代报需求</el-checkbox>
    </div>

    <div class="panel table-panel" v-loading="loading">
      <el-table :data="filteredList" style="width: 100%" row-key="id">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-items">
              <el-table :data="row.items || []" size="small" border>
                <el-table-column prop="item_name" label="物资名称" min-width="140" />
                <el-table-column prop="spec" label="规格" min-width="120" />
                <el-table-column label="申请 / 批复" width="130"><template #default="s">{{ s.row.requested_qty }} / {{ s.row.approved_qty }}</template></el-table-column>
                <el-table-column prop="claimed_qty" label="意向认领" width="100" />
                <el-table-column prop="in_transit_qty" label="在途" width="90" />
                <el-table-column prop="received_qty" label="已签收" width="100" />
                <el-table-column prop="remaining_gap_qty" label="剩余实物缺口" width="120" />
              </el-table>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="需求信息" min-width="280">
          <template #default="{ row }">
            <div class="title-link" @click="openDetail(row)">{{ row.title }}</div>
            <div class="text-muted fs-12 mt-4"><span class="num">{{ row.code }}</span> · {{ row.org_name }}</div>
            <div class="mt-8 flex gap-8 flex-wrap">
              <span v-if="row.is_proxy" class="pill pill-orange">代报{{ row.proxy_owner_confirmed ? '·已确认' : '·待归属方确认' }}</span>
              <span class="pill">{{ row.region }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态 / 紧急度" width="155">
          <template #default="{ row }">
            <StatusTag :status="row.status" />
            <div class="mt-8"><StatusTag :status="row.urgency" kind="urgency" /></div>
          </template>
        </el-table-column>
        <el-table-column label="实物到位 / 发运覆盖" min-width="200">
          <template #default="{ row }">
            <div class="progress-row"><span>已签收</span><strong>{{ fmtRate(row.stats?.fulfillment_rate) }}</strong></div>
            <el-progress :percentage="rateBar(row.stats?.fulfillment_rate)" :show-text="false" :stroke-width="7" />
            <div class="fs-11 text-muted mt-4" :title="Number(row.stats?.shipment_coverage_rate || 0) > 100 ? '覆盖率按已填运单量÷批复需求量计算、不封顶；超过 100% 部分为超额认领/饱和增援，可统筹调配或改配' : ''">发运覆盖 {{ fmtRate(row.stats?.shipment_coverage_rate) }}<span v-if="Number(row.stats?.shipment_coverage_rate || 0) > 100">（含增援）</span> · 缺口 {{ fmtNum(row.stats?.remaining_gap_qty) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="认领漏斗（人数）" width="190">
          <template #default="{ row }">
            <div class="fs-12">认领 {{ row.stats?.total_claim_people || 0 }} · 待发货 <b class="text-orange">{{ row.stats?.unshipped_people || 0 }}</b></div>
            <div class="fs-12 mt-4">运单 {{ row.stats?.waybill_people || 0 }} · <span class="text-green">签收 {{ row.stats?.received_people || 0 }}</span></div>
          </template>
        </el-table-column>
        <el-table-column label="截止时间" width="160">
          <template #default="{ row }"><span class="fs-12">{{ fmtTime(row.deadline) }}</span><div class="fs-11 text-muted">{{ remainText(row.deadline) }}</div></template>
        </el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="{ row }">
            <div class="action-wrap">
              <el-button link type="primary" size="small" @click="openDetail(row)">详情与管理</el-button>
              <el-button v-if="['DRAFT', 'RETURNED'].includes(row.status) && !isReviewerOnly" link type="success" size="small" @click="quickAction(row, 'submit')">提交审核</el-button>
              <el-button v-if="row.is_proxy && !row.proxy_owner_confirmed && (hasRole('demand', 'admin'))" link type="warning" size="small" @click="quickAction(row, 'owner_confirm')">归属方确认</el-button>
              <el-button v-if="['PENDING_REVIEW', 'PENDING_APPROVAL'].includes(row.status) && hasRole('reviewer', 'admin')" link type="warning" size="small" @click="router.push({ path: '/app/review', query: { status: row.status } })">去审核</el-button>
              <el-button v-if="row.status === 'PUBLISHED' && !isReviewerOnly" link size="small" @click="quickAction(row, 'pause')">暂停</el-button>
              <el-button v-if="row.status === 'PAUSED' && !isReviewerOnly" link type="success" size="small" @click="quickAction(row, 'resume')">恢复</el-button>
              <el-dropdown trigger="click" @command="(cmd: string) => handleMore(cmd, row)">
                <el-button link size="small">更多<el-icon><ArrowDown /></el-icon></el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="change">申请变更</el-dropdown-item>
                    <el-dropdown-item command="delist" :disabled="row.status === 'DELISTED'">下架需求</el-dropdown-item>
                    <el-dropdown-item command="close" divided>关闭需求</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !filteredList.length" description="暂无符合条件的需求记录" />
    </div>

    <DemandFormDrawer v-model="createVisible" @success="fetchList" />

    <el-drawer v-model="detailVisible" title="需求详情与状态流转" size="760px">
      <div v-loading="detailLoading">
        <template v-if="detailData">
          <div class="flex-between flex-wrap gap-12 mb-16">
            <h3 class="m-0">{{ detailData.title }}</h3>
            <StatusTag :status="detailData.status" />
          </div>
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="所属事件">{{ detailData.event_title }}</el-descriptions-item>
            <el-descriptions-item label="需求机构">{{ detailData.org_name }}</el-descriptions-item>
            <el-descriptions-item label="所在地区">{{ detailData.region }}</el-descriptions-item>
            <el-descriptions-item label="交付方式">{{ detailData.delivery_mode === 'DIRECT' ? '直送现场' : '发往仓库' }}</el-descriptions-item>
            <el-descriptions-item label="代报状态">{{ detailData.is_proxy ? (detailData.proxy_owner_confirmed ? '代报 · 归属方已确认' : '代报 · 待归属方确认') : '本机构申报' }}</el-descriptions-item>
            <el-descriptions-item label="填单时限">{{ detailData.claim_ttl_hours || 24 }} 小时</el-descriptions-item>
          </el-descriptions>
          <p class="mt-16 detail-desc">{{ detailData.description }}</p>
          <el-alert v-if="detailData.review_comment" type="warning" :closable="false" :title="'审核意见：' + detailData.review_comment" class="mb-16" />

          <div class="flex-between mb-12"><h4 class="m-0">物资明细</h4></div>
          <el-table :data="detailData.items || []" size="small" border>
            <el-table-column prop="item_name" label="物资" min-width="120" />
            <el-table-column prop="requested_qty" label="申请" width="70" />
            <el-table-column prop="approved_qty" label="批复" width="70" />
            <el-table-column prop="received_qty" label="签收" width="70" />
            <el-table-column prop="remaining_gap_qty" label="缺口" width="80" />
          </el-table>

          <template v-if="pendingChanges.length">
            <h4 class="mt-20 mb-8">待处理变更申请</h4>
            <div v-for="cr in pendingChanges" :key="cr.id" class="change-box">
              <div class="flex-between"><strong>{{ cr.type || '变更申请' }}</strong><StatusTag :status="cr.status || 'PENDING'" kind="approval" /></div>
              <p>{{ cr.reason }}</p>
              <el-button v-if="!isReviewerOnly" type="success" size="small" @click="approveChange(cr)">批准此变更</el-button>
            </div>
          </template>

          <div class="mt-20 flex flex-wrap gap-8">
            <el-button v-if="['DRAFT', 'RETURNED'].includes(detailData.status) && !isReviewerOnly" type="primary" @click="quickAction(detailData, 'submit')">提交审核</el-button>
            <el-button v-if="detailData.is_proxy && !detailData.proxy_owner_confirmed && hasRole('demand', 'admin')" type="warning" @click="quickAction(detailData, 'owner_confirm')">归属方确认代报</el-button>
            <el-button v-if="!isReviewerOnly" plain type="primary" @click="openChangeDialog(detailData)">申请变更</el-button>
            <el-button v-if="detailData.status === 'PUBLISHED' && !isReviewerOnly" plain @click="quickAction(detailData, 'pause')">暂停募集</el-button>
            <el-button v-if="detailData.status === 'PAUSED' && !isReviewerOnly" type="success" plain @click="quickAction(detailData, 'resume')">恢复募集</el-button>
            <el-button v-if="!isReviewerOnly" type="danger" plain @click="handleMore('delist', detailData)">下架需求</el-button>
          </div>

          <el-divider content-position="left">操作留痕</el-divider>
          <el-timeline>
            <el-timeline-item v-for="(log, idx) in detailData.logs || []" :key="idx" :timestamp="fmtTime(log.created_at)" :type="idx === 0 ? 'success' : ''">
              <strong>{{ actionLabel(log.action) }}</strong> <span class="text-muted fs-12">由 {{ log.operator_name || '系统' }} 操作</span>
              <p v-if="log.comment" class="log-comment">{{ log.comment }}</p>
            </el-timeline-item>
          </el-timeline>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Search } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import { hasRole } from '../../auth'
import { actionLabel, fmtNum, fmtRate, fmtTime, rateBar, remainText, statusLabel } from '../../utils/format'
import StatusTag from '../../components/StatusTag.vue'
import DemandFormDrawer from '../../components/DemandFormDrawer.vue'

const router = useRouter()
const loading = ref(false)
const list = ref<any[]>([])
const keyword = ref('')
const status = ref('')
const proxyOnly = ref(false)
const createVisible = ref(false)
const detailVisible = ref(false)
const detailLoading = ref(false)
const detailData = ref<any>(null)

const isReviewerOnly = computed(() => hasRole('reviewer') && !hasRole('demand', 'admin'))

const demandStatuses: Record<string, { label: string }> = {
  DRAFT: { label: '草稿' },
  PENDING_REVIEW: { label: '待初审' },
  RETURNED: { label: '退回补正' },
  PENDING_APPROVAL: { label: '待批复' },
  PUBLISHED: { label: '募集/履约中' },
  PAUSED: { label: '已暂停' },
  REJECTED: { label: '已驳回' },
  DELISTED: { label: '已下架' },
  COMPLETED: { label: '已完成' },
}

const filteredList = computed(() =>
  list.value.filter((d) => {
    if (status.value && d.status !== status.value) return false
    if (proxyOnly.value && !d.is_proxy) return false
    if (keyword.value) {
      const q = keyword.value.toLowerCase()
      return `${d.title}${d.code}${d.org_name}`.toLowerCase().includes(q)
    }
    return true
  }),
)
const pendingChanges = computed(() => (detailData.value?.change_requests || []).filter((c: any) => ['PENDING', 'PENDING_REVIEW'].includes(c.status)))

function countBy(s: string) {
  return list.value.filter((d) => d.status === s).length
}

async function fetchList() {
  loading.value = true
  try {
    const params: any = {}
    if (!hasRole('reviewer', 'admin')) params.mine = true
    else params.manage = true
    const res = await http.get('/demands', { params })
    list.value = Array.isArray(res.data) ? res.data : []
  } catch (err) {
    toastError(err, '加载需求列表失败')
  } finally {
    loading.value = false
  }
}

async function openDetail(row: any) {
  detailVisible.value = true
  detailLoading.value = true
  try {
    const res = await http.get(`/demands/${row.id}`)
    detailData.value = res.data
  } catch (err) {
    detailData.value = row
  } finally {
    detailLoading.value = false
  }
}

async function doAction(row: any, action: string, comment = '', payload: any = {}) {
  try {
    await http.post(`/demands/${row.id}/action`, { action, comment, payload })
    ElMessage.success(`已执行：${actionLabel(action)}`)
    await fetchList()
    if (detailVisible.value && detailData.value?.id === row.id) openDetail(row)
  } catch (err) {
    toastError(err, `${actionLabel(action)}失败`)
  }
}

async function quickAction(row: any, action: string) {
  if (action === 'submit') {
    if (row.is_proxy && !row.proxy_owner_confirmed) {
      ElMessage.warning('该需求属于代报，需归属方确认（owner_confirm）后才能提交审核')
      return
    }
    try {
      await ElMessageBox.confirm('提交后将进入初审流程，是否确认提交？', '提交审核', { type: 'info' })
      await doAction(row, 'submit', '需求方确认提交审核')
    } catch {
      // cancelled
    }
    return
  }
  const label = actionLabel(action)
  try {
    await ElMessageBox.confirm(`确认执行“${label}”？该操作将记录到状态留痕中。`, label, { type: 'warning' })
    await doAction(row, action, `需求方执行${label}`)
  } catch {
    // cancelled
  }
}

async function openChangeDialog(row: any) {
  try {
    const { value: reason } = await ElMessageBox.prompt('请详细说明现场需求变化原因，审核与需求方确认后生效。', '申请需求变更', {
      inputPlaceholder: '例如：安置点实际接收人数增加，需追加保温毯 200 条',
      inputValidator: (v: string) => Boolean(v && v.trim()) || '请填写变更原因',
      inputType: 'textarea',
    })
    let title: string | undefined
    try {
      const res = await ElMessageBox.prompt('如需修改需求标题可在此填写，留空则保持不变。', '变更标题（可选）', { inputValue: row.title })
      title = res.value
    } catch {
      // keep original title
    }
    await doAction(row, 'request_change', reason.trim(), { reason: reason.trim(), title: title || row.title })
  } catch {
    // cancelled
  }
}

async function approveChange(cr: any) {
  try {
    await ElMessageBox.confirm('确认批准此变更申请？', '批准变更', { type: 'info' })
    await doAction(detailData.value, 'approve_change', '需求方批准变更申请', { change_id: cr.id, id: cr.id })
  } catch {
    // cancelled
  }
}

async function handleMore(cmd: string, row: any) {
  if (cmd === 'change') return openChangeDialog(row)
  const text = cmd === 'delist' ? '下架' : '关闭'
  try {
    const { value } = await ElMessageBox.prompt(`确定${text}需求“${row.title}”？请填写原因以便公开留痕。`, `${text}需求`, {
      type: 'warning',
      inputValue: cmd === 'delist' ? '现场物资已获统筹调配，暂时下架' : '需求履约完毕，关闭募集',
      inputValidator: (v: string) => Boolean(v && v.trim()) || '请填写原因',
    })
    await doAction(row, cmd, value.trim(), { reason: value.trim() })
  } catch {
    // cancelled
  }
}
void statusLabel
onMounted(fetchList)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 20px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  padding: 18px 22px;
  border-radius: 18px;
  background: linear-gradient(135deg, #fff, #f2f8f6);
  border: 1px solid var(--line);
}
.kpi-strip span { font-size: 12px; color: #687b82; display: block; }
.kpi-strip strong { font-size: 26px; }
.table-panel { padding: 16px; }
.expand-items { padding: 12px 20px 16px 48px; background: #f8fafa; }
.title-link { font-weight: 800; color: #142a33; cursor: pointer; font-size: 14px; }
.title-link:hover { color: #176b63; }
.action-wrap { display: flex; align-items: center; flex-wrap: wrap; }
.action-wrap .el-button { margin-left: 6px; }
.fs-11 { font-size: 11px; }
.fs-12 { font-size: 12px; }
.mt-4 { margin-top: 4px; }
.m-0 { margin: 0; }
.detail-desc { color: #4c626a; line-height: 1.75; background: #f7f9f9; padding: 12px 14px; border-radius: 12px; }
.change-box { padding: 12px 14px; border-radius: 12px; background: #fff8ef; border: 1px solid rgba(233,120,61,.2); margin-bottom: 10px; }
.change-box p { margin: 6px 0; font-size: 13px; }
.log-comment { margin: 6px 0 0; font-size: 12px; color: #5d7279; background: #f3f7f6; padding: 8px 10px; border-radius: 8px; }
@media (max-width: 800px) { .kpi-strip { grid-template-columns: 1fr 1fr; } }
</style>
