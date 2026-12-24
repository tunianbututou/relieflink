<template>
  <div>
    <div class="page-head">
      <div>
        <h2>审核与批复中心</h2>
        <p>初审核验真实性与规范性，批复确认可执行物资数量。初审与批复职责分离、全程留痕。</p>
      </div>
      <el-button round :icon="Refresh" @click="loadAll">刷新列表</el-button>
    </div>

    <div class="review-tabs-card panel mb-16">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane :label="`待初审 (${counts.PENDING_REVIEW || 0})`" name="PENDING_REVIEW" />
        <el-tab-pane :label="`待批复 (${counts.PENDING_APPROVAL || 0})`" name="PENDING_APPROVAL" />
        <el-tab-pane :label="`退回补正 (${counts.RETURNED || 0})`" name="RETURNED" />
        <el-tab-pane :label="`已驳回 (${counts.REJECTED || 0})`" name="REJECTED" />
        <el-tab-pane :label="`已上架 (${counts.PUBLISHED || 0})`" name="PUBLISHED" />
        <el-tab-pane label="全部需求" name="ALL" />
      </el-tabs>

      <div class="flex-between flex-wrap gap-12 mb-16">
        <el-input v-model="keyword" clearable placeholder="搜索标题、编号、机构名称" style="width: 280px" :prefix-icon="Search" />
        <span class="text-muted fs-12">当前显示 {{ filteredList.length }} 项 · 点击“详情与处理”展开物资、凭证与操作</span>
      </div>

      <el-table :data="filteredList" v-loading="loading" style="width: 100%" row-key="id">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="expand-box">
              <div class="expand-desc"><strong>背景说明：</strong>{{ row.description || '—' }}</div>
              <el-table :data="row.items || []" size="small" border>
                <el-table-column prop="item_name" label="物资名称" min-width="150" />
                <el-table-column prop="spec" label="规格" width="130" />
                <el-table-column prop="requested_qty" label="申请数量" width="100" />
                <el-table-column prop="approved_qty" label="当前批复" width="100" />
                <el-table-column prop="unit" label="单位" width="80" />
                <el-table-column prop="packaging_spec" label="包装规格" min-width="120" />
              </el-table>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="需求与申报机构" min-width="280">
          <template #default="{ row }">
            <div class="title-link" @click="openReview(row)">{{ row.title }}</div>
            <div class="fs-12 text-muted mt-4">{{ row.code }} · {{ row.org_name }} · {{ row.region }}</div>
            <div class="mt-8 flex gap-8"><span v-if="row.is_proxy" class="pill pill-orange">代报</span><StatusTag :status="row.urgency" kind="urgency" /></div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="120">
          <template #default="{ row }"><StatusTag :status="row.status" /></template>
        </el-table-column>
        <el-table-column label="物资种类 / 缺口" width="150">
          <template #default="{ row }">
            <strong>{{ row.items?.length || 0 }} 类物资</strong>
            <div class="fs-12 text-muted mt-4">缺口 {{ fmtNum(row.stats?.remaining_gap_qty || row.stats?.required_qty) }}</div>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" width="165">
          <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="审核操作" width="310" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'PENDING_REVIEW'" link type="success" size="small" @click="openCommentAction(row, 'review_pass')">初审通过</el-button>
            <el-button v-if="row.status === 'PENDING_REVIEW'" link type="warning" size="small" @click="openCommentAction(row, 'review_return')">退回</el-button>
            <el-button v-if="row.status === 'PENDING_REVIEW'" link type="danger" size="small" @click="openCommentAction(row, 'review_reject')">驳回</el-button>
            <el-button v-if="row.status === 'PENDING_APPROVAL'" type="primary" size="small" plain @click="openReview(row)">批复上架</el-button>
            <el-button link type="primary" size="small" @click="openReview(row)">详情与处理</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !filteredList.length" description="当前分类下暂无待处理需求" :image-size="72" />
    </div>

    <el-drawer v-model="drawerVisible" title="需求审核详情" size="800px">
      <div v-loading="detailLoading">
        <template v-if="detail">
          <div class="detail-hero">
            <div class="flex-between mb-8"><StatusTag :status="detail.status" /><span class="num fs-12 text-muted">{{ detail.code }}</span></div>
            <h3 class="m-0">{{ detail.title }}</h3>
            <p class="text-muted fs-13 mt-8 mb-0">{{ detail.event_title }} · {{ detail.org_name }}（{{ detail.region }}）</p>
          </div>

          <el-descriptions :column="2" border size="small" class="mt-16">
            <el-descriptions-item label="详细地址" :span="2">{{ detail.address }}</el-descriptions-item>
            <el-descriptions-item label="交付方式">{{ detail.delivery_mode === 'DIRECT' ? '直送现场' : '发往仓库' }}</el-descriptions-item>
            <el-descriptions-item label="截止时间">{{ fmtTime(detail.deadline) }}</el-descriptions-item>
            <el-descriptions-item label="代报标识">{{ detail.is_proxy ? (detail.proxy_owner_confirmed ? '代报 · 已确认归属' : '代报 · 未确认归属') : '机构直报' }}</el-descriptions-item>
            <el-descriptions-item label="认领填单时限">{{ detail.claim_ttl_hours || 24 }} 小时</el-descriptions-item>
          </el-descriptions>
          <div class="desc-box mt-12">{{ detail.description }}</div>
          <el-alert v-if="detail.review_comment" type="info" :closable="false" :title="'上次审核意见：' + detail.review_comment" class="mt-12" />

          <h4 class="section-h mt-20">物资明细{{ detail.status === 'PENDING_APPROVAL' ? '与批复数量调整' : '' }}</h4>
          <el-table :data="detail.items || []" size="small" border>
            <el-table-column label="物资 / 规格" min-width="170">
              <template #default="{ row }"><strong>{{ row.item_name }}</strong><div class="fs-11 text-muted">{{ row.spec }} · {{ row.packaging_spec }}</div></template>
            </el-table-column>
            <el-table-column label="申请数" width="90"><template #default="{ row }">{{ row.requested_qty }} {{ row.unit }}</template></el-table-column>
            <el-table-column label="批复数量（可调整）" width="180">
              <template #default="{ row }">
                <el-input-number v-if="detail.status === 'PENDING_APPROVAL'" v-model="approvedMap[row.id]" :min="0" :max="Math.ceil(Number(row.requested_qty || 0) * 2)" size="small" controls-position="right" />
                <strong v-else>{{ row.approved_qty ?? row.requested_qty }}</strong>
              </template>
            </el-table-column>
          </el-table>

          <h4 class="section-h mt-20">佐证材料与状态记录</h4>
          <div v-if="detail.evidence?.length" class="flex flex-wrap gap-8 mb-12">
            <el-button v-for="(ev, idx) in detail.evidence" :key="idx" tag="a" :href="ev.url" target="_blank" size="small" plain type="primary">{{ ev.name }}</el-button>
          </div>
          <p v-else class="text-muted fs-12 mb-12">未附加公开图片凭证，请重点核对机构、地址与物资描述。</p>

          <el-timeline v-if="detail.logs?.length">
            <el-timeline-item v-for="(log, idx) in detail.logs" :key="idx" :timestamp="fmtTime(log.created_at)" :type="idx === 0 ? 'success' : ''">
              {{ actionLabel(log.action) }} · {{ log.operator_name }} <span v-if="log.comment"> — {{ log.comment }}</span>
            </el-timeline-item>
          </el-timeline>

          <div v-if="detail.status === 'PENDING_REVIEW'" class="review-action-bar mt-20">
            <h4 class="m-0 mb-12">初审处理</h4>
            <el-button type="success" @click="openCommentAction(detail, 'review_pass')">初审通过</el-button>
            <el-button type="warning" plain @click="openCommentAction(detail, 'review_return')">退回补正</el-button>
            <el-button type="danger" plain @click="openCommentAction(detail, 'review_reject')">驳回申请</el-button>
          </div>

          <div v-if="detail.status === 'PENDING_APPROVAL'" class="approve-box mt-20">
            <div class="flex-between mb-12">
              <h4 class="m-0">最终批复上架</h4>
              <span class="pill pill-orange">批复合计 {{ totalApproved }} 件/单位</span>
            </div>
            <el-input v-model="approveComment" type="textarea" :rows="3" placeholder="填写批复意见，例如：同意按现场核定数量上架，请严格按 24 小时规则跟催认领。" />
            <div class="flex-between mt-12 flex-wrap gap-8">
              <span class="fs-12 text-muted">调整上方“批复数量”后点击确认，系统将按批复数上架。</span>
              <el-button type="primary" class="btn-orange" size="large" :loading="submitting" @click="submitApprove">确认批复并上架</el-button>
            </div>
          </div>
        </template>
      </div>
    </el-drawer>

    <el-dialog v-model="commentDialog" :title="commentTitle" width="520px">
      <el-form label-position="top">
        <el-form-item :label="commentLabel">
          <el-input v-model="commentText" type="textarea" :rows="4" maxlength="300" show-word-limit :placeholder="commentPlaceholder" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="commentDialog = false">取消</el-button>
        <el-button :type="commentAction === 'review_reject' ? 'danger' : commentAction === 'review_pass' ? 'success' : 'warning'" :loading="submitting" @click="submitCommentAction">确认提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import { actionLabel, fmtNum, fmtTime } from '../../utils/format'
import StatusTag from '../../components/StatusTag.vue'

const route = useRoute()
const initialStatus = String(route.query.status || 'PENDING_REVIEW')
const validTabs = ['PENDING_REVIEW', 'PENDING_APPROVAL', 'RETURNED', 'REJECTED', 'PUBLISHED', 'ALL']
const activeTab = ref(validTabs.includes(initialStatus) ? initialStatus : 'PENDING_REVIEW')
const keyword = ref('')
const allList = ref<any[]>([])
const list = ref<any[]>([])
const loading = ref(false)
const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<any>(null)
const approvedMap = reactive<Record<string, number>>({})
const approveComment = ref('同意批复上架，请需求方按批复数量与交付指引统筹接收，并及时跟催超时未填单认领。')
const submitting = ref(false)
const commentDialog = ref(false)
const commentAction = ref('')
const commentTarget = ref<any>(null)
const commentText = ref('')

const counts = computed(() => {
  const c: Record<string, number> = {}
  for (const s of validTabs) c[s] = s === 'ALL' ? allList.value.length : allList.value.filter((d) => d.status === s).length
  return c
})

const filteredList = computed(() =>
  list.value.filter((d) => {
    if (!keyword.value) return true
    return `${d.title}${d.code}${d.org_name}`.toLowerCase().includes(keyword.value.toLowerCase())
  }),
)

const commentTitle = computed(() => ({ review_pass: '初审通过确认', review_return: '退回补正意见', review_reject: '驳回需求确认' } as any)[commentAction.value] || '审核意见')
const commentLabel = computed(() => (commentAction.value === 'review_pass' ? '初审意见（可选）' : '审核处理意见（必填）'))
const commentPlaceholder = computed(() => (commentAction.value === 'review_return' ? '请具体指出需要补充或修正的信息，方便申报方一次改对' : commentAction.value === 'review_reject' ? '请说明不予通过的原因' : '信息核验完整，同意进入批复环节'))

const totalApproved = computed(() => Object.values(approvedMap).reduce((a, b) => a + Number(b || 0), 0))

async function loadAll() {
  loading.value = true
  try {
    const [allRes, tabRes] = await Promise.all([http.get('/demands', { params: { manage: true } }), http.get('/demands', { params: activeTab.value === 'ALL' ? { manage: true } : { manage: true, status: activeTab.value } })])
    allList.value = allRes.data || []
    list.value = tabRes.data || []
  } catch (err) {
    toastError(err, '加载审核列表失败')
  } finally {
    loading.value = false
  }
}

function onTabChange() {
  loadAll()
}

async function openReview(row: any) {
  drawerVisible.value = true
  detailLoading.value = true
  try {
    const res = await http.get(`/demands/${row.id}`)
    detail.value = res.data
  } catch {
    detail.value = row
  } finally {
    detailLoading.value = false
  }
  Object.keys(approvedMap).forEach((k) => delete approvedMap[k])
  for (const it of detail.value?.items || []) approvedMap[it.id] = Number(it.approved_qty || it.requested_qty || 0)
}

function openCommentAction(row: any, action: string) {
  commentTarget.value = row
  commentAction.value = action
  commentText.value = action === 'review_pass' ? '申报信息完整、物资描述清晰，初审通过。' : ''
  commentDialog.value = true
}

async function submitCommentAction() {
  if (commentAction.value !== 'review_pass' && !commentText.value.trim()) {
    ElMessage.warning('退回或驳回必须填写具体审核意见')
    return
  }
  submitting.value = true
  try {
    await http.post(`/demands/${commentTarget.value.id}/action`, { action: commentAction.value, comment: commentText.value.trim(), payload: {} })
    ElMessage.success('审核意见已提交并记录留痕')
    commentDialog.value = false
    drawerVisible.value = false
    await loadAll()
  } catch (err) {
    toastError(err, '审核操作失败')
  } finally {
    submitting.value = false
  }
}

async function submitApprove() {
  if (!detail.value) return
  submitting.value = true
  try {
    const itemChanges = (detail.value.items || []).map((it: any) => ({ item_id: it.id, id: it.id, approved_qty: Number(approvedMap[it.id] ?? it.requested_qty) }))
    await http.post(`/demands/${detail.value.id}/action`, {
      action: 'approve',
      comment: approveComment.value,
      payload: {
        approved_qty: totalApproved.value,
        reason: approveComment.value,
        title: detail.value.title,
        item_changes: itemChanges,
      },
    })
    ElMessage.success('批复完成，需求已上架进入公开募集 / 履约')
    drawerVisible.value = false
    await loadAll()
  } catch (err) {
    toastError(err, '批复失败，请检查批复数量或权限')
  } finally {
    submitting.value = false
  }
}

onMounted(loadAll)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 20px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.review-tabs-card { padding: 8px 22px 20px; }
.expand-box { padding: 12px 20px 16px 48px; background: #f8fafa; }
.expand-desc { margin-bottom: 12px; font-size: 13px; color: #4c626a; }
.title-link { font-weight: 800; cursor: pointer; }
.title-link:hover { color: #176b63; }
.detail-hero { padding: 18px 20px; border-radius: 16px; background: linear-gradient(135deg, #eff8f5, #f9f6ef); }
.detail-hero h3 { font-size: 21px; }
.desc-box { padding: 12px 14px; border-radius: 12px; background: #f7f9f9; color: #4c626a; line-height: 1.75; }
.section-h { margin-bottom: 12px; font-size: 15px; }
.review-action-bar { padding: 16px; border-radius: 14px; background: #f3f8f7; }
.approve-box { padding: 18px; border-radius: 16px; background: #fff8f1; border: 1px solid rgba(233, 120, 61, 0.24); }
.fs-11 { font-size: 11px; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.m-0 { margin: 0; }
.mb-0 { margin-bottom: 0; }
.mt-8 { margin-top: 8px; }
</style>
