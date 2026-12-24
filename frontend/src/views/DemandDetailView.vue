<template>
  <div>
    <PublicHeader />

    <div class="page-container detail-wrap">
      <div class="breadcrumb-bar">
        <el-button link @click="router.back()"><el-icon><ArrowLeft /></el-icon>返回</el-button>
        <span>/</span>
        <router-link to="/demands">需求大厅</router-link>
        <span v-if="demand">/ {{ demand.event_title }}</span>
      </div>

      <div v-if="loading" class="panel"><el-skeleton :rows="8" animated /></div>
      <div v-else-if="error" class="panel">
        <el-result icon="warning" title="无法加载需求详情" :sub-title="error">
          <template #extra>
            <el-button type="primary" @click="fetchDetail">重试</el-button>
            <el-button @click="router.push('/demands')">返回需求大厅</el-button>
          </template>
        </el-result>
      </div>

      <template v-else-if="demand">
        <section class="detail-head panel">
          <div class="detail-head-main">
            <div class="flex flex-wrap gap-8 mb-12">
              <StatusTag :status="demand.urgency" kind="urgency" />
              <StatusTag :status="demand.status" />
              <span v-if="demand.is_proxy" class="pill pill-orange">机构代报 · 已归属确认</span>
              <span v-for="tag in demand.tags || []" :key="tag" class="pill pill-green">{{ tag }}</span>
            </div>
            <h1>{{ demand.title }}</h1>
            <div class="meta-line">
              <span><el-icon><OfficeBuilding /></el-icon>{{ demand.org_name }}</span>
              <span><el-icon><Location /></el-icon>{{ demand.region }} · {{ demand.address }}</span>
              <span><el-icon><View /></el-icon>{{ demand.view_count || 0 }} 次浏览</span>
            </div>
          </div>
          <div class="head-actions">
            <el-button size="large" round plain @click="shareLink"><el-icon class="mr-4"><Share /></el-icon>分享需求</el-button>
            <el-button v-if="demand.status === 'PUBLISHED'" size="large" type="primary" class="btn-orange" round @click="openClaim"><el-icon class="mr-4"><Pointer /></el-icon>我要捐</el-button>
          </div>
        </section>

        <el-alert v-if="demand.review_comment" type="info" :closable="false" show-icon class="mb-16" title="审核 / 批复说明" :description="demand.review_comment" />
        <el-alert v-if="demand.delist_reason" type="warning" :closable="false" show-icon class="mb-16" title="下架 / 暂停原因" :description="demand.delist_reason" />

        <div class="layout-sidebar">
          <div class="left-col">
            <div class="panel">
              <div class="section-mini-head">
                <h3>物资缺口与履约明细</h3>
                <span class="pill pill-green">签收才计入到位</span>
              </div>
              <div class="table-scroll">
                <el-table :data="demand.items || []" style="width: 100%" show-summary :summary-method="summaryMethod">
                  <el-table-column label="物资 / 规格" min-width="175">
                    <template #default="{ row }">
                      <strong>{{ row.item_name }}</strong>
                      <div class="text-muted fs-12">{{ row.spec || '常规规格' }} · {{ row.category }}<span v-if="row.packaging_spec"> · {{ row.packaging_spec }}</span></div>
                    </template>
                  </el-table-column>
                  <el-table-column label="申请 / 批复" width="130">
                    <template #default="{ row }">
                      <span class="num">{{ fmtNum(row.approved_qty || row.requested_qty) }}</span>
                      <span class="text-muted"> / {{ fmtNum(row.requested_qty) }}</span>
                      <div class="text-muted fs-11">单位：{{ row.unit }}</div>
                    </template>
                  </el-table-column>
                  <el-table-column label="意向认领" width="100">
                    <template #default="{ row }"><span class="num text-muted">{{ fmtNum(row.claimed_qty) }}</span><div class="fs-11 text-muted">非实物</div></template>
                  </el-table-column>
                  <el-table-column label="在途 / 运单" width="110">
                    <template #default="{ row }"><span class="num text-orange">{{ fmtNum(row.in_transit_qty || row.waybill_qty) }}</span><div class="fs-11 text-muted">运单 {{ fmtNum(row.waybill_qty) }}</div></template>
                  </el-table-column>
                  <el-table-column label="已签收实物" width="115">
                    <template #default="{ row }"><strong class="text-green num fs-15">{{ fmtNum(row.received_qty) }}</strong><div class="fs-11 text-muted" title="需求口径入库量：仅计本需求已签收运单确认入库量，不含仓库期初储备">需求入库 {{ fmtNum(row.inbound_qty) }}</div></template>
                  </el-table-column>
                  <el-table-column label="剩余实物缺口" width="110">
                    <template #default="{ row }"><strong class="num">{{ fmtNum(row.remaining_gap_qty) }}</strong></template>
                  </el-table-column>
                  <el-table-column label="未认领余量" width="105">
                    <template #default="{ row }"><span class="num">{{ fmtNum(row.remaining_unclaimed_qty) }}</span></template>
                  </el-table-column>
                </el-table>
              </div>
              <div class="notice-strip mt-16">
                <el-icon class="shrink-0" size="18" color="#176b63"><InfoFilled /></el-icon>
                <div>“意向认领”只代表捐赠人表达意愿；未填运单的认领可能超时释放，“在途 / 运单”也不等于已经送到受灾群众手中。</div>
              </div>
            </div>

            <div class="panel mt-20">
              <div class="section-mini-head"><h3>交付与联系信息</h3></div>
              <el-descriptions :column="2" border>
                <el-descriptions-item label="需求机构">{{ demand.org_name || '—' }}</el-descriptions-item>
                <el-descriptions-item label="期望截止">{{ fmtTime(demand.deadline) }}（{{ remainText(demand.deadline) }}）</el-descriptions-item>
                <el-descriptions-item label="交付方式">{{ deliveryModeLabel(demand.delivery_mode) }}</el-descriptions-item>
                <el-descriptions-item label="物流费用承担">{{ costBearerLabel(demand.cost_bearer) }}</el-descriptions-item>
                <el-descriptions-item label="收货地址" :span="2">{{ demand.address || demand.region }}</el-descriptions-item>
                <el-descriptions-item label="认领填单规则" :span="2">默认 {{ demand.claim_ttl_hours || 24 }} 小时填写运单 · 饱和策略：{{ demand.saturation_policy || 'ALLOW' }}</el-descriptions-item>
              </el-descriptions>
              <div class="desc-block">
                <h4>需求背景说明</h4>
                <p>{{ demand.description || '暂无补充说明，请以物资明细和现场联系人确认为准。' }}</p>
              </div>
            </div>

            <div class="panel mt-20">
              <el-tabs>
                <el-tab-pane label="审核与履约留痕">
                  <el-timeline v-if="detail.funnel || (detail.logs && detail.logs.length)">
                    <el-timeline-item v-for="(log, idx) in detail.logs || []" :key="idx" :timestamp="fmtTime(log.created_at)" :type="idx === 0 ? 'success' : ''">
                      <strong>{{ actionLabel(log.action) }}</strong>
                      <span class="text-muted"> · {{ log.operator_name || '系统' }}</span>
                      <div v-if="log.to_status" class="mt-8 fs-12 text-muted">{{ statusLabel(log.from_status) }} → {{ statusLabel(log.to_status) }}</div>
                      <p v-if="log.comment" class="log-comment">{{ log.comment }}</p>
                    </el-timeline-item>
                  </el-timeline>
                  <el-empty v-else description="暂无公开状态流转记录" :image-size="60" />

                  <template v-if="detail.change_requests?.length">
                    <el-divider content-position="left">变更申请记录</el-divider>
                    <div v-for="cr in detail.change_requests" :key="cr.id" class="change-card">
                      <div class="flex-between"><strong>{{ cr.type || '需求变更' }}</strong><StatusTag :status="cr.status || 'PENDING'" kind="approval" /></div>
                      <p>{{ cr.reason }}</p>
                      <small class="text-muted">{{ fmtTime(cr.created_at) }}</small>
                    </div>
                  </template>
                </el-tab-pane>
                <el-tab-pane :label="`公开凭证材料 (${detail.evidence?.length || 0})`">
                  <div v-if="detail.evidence?.length" class="evidence-list">
                    <a v-for="(ev, idx) in detail.evidence" :key="idx" :href="ev.url" target="_blank" rel="noopener" class="evidence-item">
                      <el-icon color="#176b63" :size="22"><Document /></el-icon>
                      <span>{{ ev.name }}</span>
                      <el-icon class="ml-auto"><TopRight /></el-icon>
                    </a>
                  </div>
                  <el-empty v-else description="暂无公开附件凭证" :image-size="60" />
                </el-tab-pane>
              </el-tabs>
            </div>

            <div v-if="detail.viewer_claims?.length" class="panel mt-20">
              <div class="section-mini-head"><h3>我在本需求下的认领</h3></div>
              <div class="my-claim-list">
                <div v-for="c in detail.viewer_claims" :key="c.id" class="my-claim-item">
                  <div>
                    <strong>{{ c.code || '认领单' }}</strong>
                    <div class="text-muted fs-12 mt-8">{{ (c.items || []).map((i: any) => `${i.item_name}×${i.qty}`).join('、') }} · {{ fmtTime(c.created_at) }}</div>
                  </div>
                  <div class="flex-center gap-8">
                    <StatusTag :status="c.status" kind="claim" />
                    <el-button v-if="c.status === 'PENDING_SHIPMENT'" size="small" type="primary" @click="openShip(c)">填运单</el-button>
                  </div>
                </div>
              </div>
            </div>

            <div class="panel mt-20">
              <div class="section-mini-head">
                <h3>公开物流到达动态</h3>
                <el-button link type="primary" @click="router.push('/track')">进入物流查询<el-icon><ArrowRight /></el-icon></el-button>
              </div>
              <div v-if="demand.recent_shipments?.length" class="shipment-feed">
                <div v-for="s in demand.recent_shipments" :key="s.id" class="feed-item" @click="router.push('/track')">
                  <div class="feed-icon"><el-icon :size="20"><Van /></el-icon></div>
                  <div class="flex-1">
                    <div class="flex-between"><strong>{{ s.carrier || '物流运单' }} · {{ s.tracking_no_masked || '单号脱敏' }}</strong><StatusTag :status="s.status" kind="shipment" /></div>
                    <div class="text-muted fs-12 mt-8">捐赠人 {{ s.donor_name || '爱心人士' }} · 发运 {{ fmtNum(s.total_qty) }} 件/单位</div>
                    <div class="text-muted fs-11 mt-8">{{ s.signed_at ? `已于 ${fmtTime(s.signed_at)} 签收` : `创建于 ${fmtTime(s.created_at)}` }}</div>
                  </div>
                </div>
              </div>
              <el-empty v-else description="暂无已公开运单的到达记录，期待您的第一单驰援" :image-size="68" />
            </div>
          </div>

          <aside class="right-side sticky-side">
            <div class="donate-card">
              <div class="donate-top">
                <div class="flex-between">
                  <span class="donate-eyebrow">实时履约进度</span>
                  <span class="pill-dark">{{ remainText(demand.deadline) }}</span>
                </div>
                <div class="big-rate num">{{ fmtRate(receivedRate) }}</div>
                <div class="big-rate-label">实物到位率（按已签收 {{ fmtNum(stats.received_qty) }} / {{ fmtNum(stats.required_qty) }}）</div>
                <el-progress :percentage="rateBar(receivedRate)" :show-text="false" :stroke-width="11" color="#5fe0c2" class="mt-12" />
                <div class="gap-line">
                  <span>剩余实物缺口</span>
                  <strong class="num">{{ fmtNum(stats.remaining_gap_qty) }} 件/单位</strong>
                </div>
              </div>

              <div class="donate-body">
                <div class="funnel-heading">
                  <strong>认领漏斗（按人数）</strong>
                  <span>非实物数量</span>
                </div>
                <div class="funnel-grid-2">
                  <div><b class="num">{{ stats.total_claim_people ?? funnel.total_claim_people ?? 0 }}</b><span>累计认领人数</span></div>
                  <div class="warn-cell"><b class="num">{{ stats.unshipped_people ?? funnel.unshipped_people ?? 0 }}</b><span>待发货认领人数</span></div>
                  <div><b class="num">{{ stats.waybill_people ?? funnel.waybill_people ?? 0 }}</b><span>已填运单人数</span></div>
                  <div class="green-cell"><b class="num">{{ stats.received_people ?? funnel.received_people ?? 0 }}</b><span>已到货签收人数</span></div>
                </div>

                <div class="mini-funnel-chart">
                  <EChart :option="funnelOption" height="185" />
                </div>

                <div class="coverage-box">
                  <div class="flex-between fs-12">
                    <span>在途 + 已发运覆盖率</span>
                    <strong>{{ fmtRate(coverageRate) }}</strong>
                  </div>
                  <div class="thin-bar mt-8"><span :style="{ width: rateBar(coverageRate) + '%' }"></span></div>
                  <div class="fs-11 text-muted mt-8">{{ Number(coverageRate) > 100 ? '独立参考指标（按运单量计算不封顶），超出 100% 部分为超额认领/饱和增援，不代表已送达或已入库' : '独立参考指标，不代表已送达或已入库' }}</div>
                </div>

                <div class="intent-alerts">
                  <div class="intent-row">
                    <el-icon color="#e9783d"><Clock /></el-icon>
                    <span>待发货认领量 <b>{{ fmtNum(stats.unshipped_claim_qty) }}</b>（意向占用，未计入实物到位）</span>
                  </div>
                  <div class="intent-row">
                    <el-icon color="#7a8b91"><RefreshLeft /></el-icon>
                    <span>超时未填单已释放 <b>{{ stats.expired_count ?? funnel.expired_count ?? 0 }}</b> 单</span>
                  </div>
                </div>

                <div v-if="Number(coverageRate) >= 100" class="saturation-alert">
                  <div class="flex-center gap-8 font-bold">
                    <el-icon color="#e9783d" :size="19"><WarningFilled /></el-icon>
                    <strong>在途与已发运已覆盖需求</strong>
                  </div>
                  <p>仍欢迎饱和增援，需求方将统筹调配或联系改配。您可在认领弹窗中确认后继续提交。</p>
                </div>

                <el-button v-if="demand.status === 'PUBLISHED'" type="primary" size="large" class="btn-orange w-full donate-main-btn" @click="openClaim">
                  <el-icon class="mr-6"><Pointer /></el-icon>我要捐（{{ demand.claim_ttl_hours || 24 }}h 内填单）
                </el-button>
                <el-button v-else size="large" class="w-full" disabled>{{ statusLabel(demand.status) }}</el-button>
                <p class="ttl-tip">提交认领仅代表意向；超时自动释放且不记为已捐。全程免费，无需支付任何平台费用。</p>
              </div>
            </div>
          </aside>
        </div>
      </template>
    </div>

    <ClaimDialog v-model="claimVisible" :demand="demand || {}" @claimed="fetchDetail" />
    <ShipDialog v-model="shipVisible" :claim="activeClaim" @success="fetchDetail" />
    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { http, toastError } from '../api'
import { authState } from '../auth'
import { actionLabel, costBearerLabel, deliveryModeLabel, fmtNum, fmtRate, fmtTime, rateBar, remainText, statusLabel } from '../utils/format'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import StatusTag from '../components/StatusTag.vue'
import ClaimDialog from '../components/ClaimDialog.vue'
import ShipDialog from '../components/ShipDialog.vue'
import EChart from '../components/EChart.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const error = ref('')
const demand = ref<any>(null)
const detail = ref<any>({})
const claimVisible = ref(false)
const shipVisible = ref(false)
const activeClaim = ref<any>(null)

const stats = computed(() => demand.value?.stats || {})
const funnel = computed(() => detail.value.funnel || {})
const receivedRate = computed(() => stats.value.fulfillment_rate ?? (stats.value.required_qty ? (Number(stats.value.received_qty || 0) / stats.value.required_qty) * 100 : 0))
const coverageRate = computed(() => stats.value.shipment_coverage_rate || 0)

const funnelOption = computed(() => ({
  tooltip: { trigger: 'item', formatter: '{b}：{c} 人' },
  series: [
    {
      type: 'pie',
      radius: ['48%', '72%'],
      center: ['50%', '50%'],
      label: { show: false },
      data: [
        { name: '待发货认领', value: stats.value.unshipped_people || funnel.value.unshipped_people || 0, itemStyle: { color: '#e9783d' } },
        { name: '已填运单', value: stats.value.waybill_people || funnel.value.waybill_people || 0, itemStyle: { color: '#4d8ea8' } },
        { name: '已到货签收', value: stats.value.received_people || funnel.value.received_people || 0, itemStyle: { color: '#176b63' } },
      ],
    },
  ],
}))

async function fetchDetail() {
  loading.value = !demand.value
  error.value = ''
  try {
    const res = await http.get(`/demands/${route.params.id}`)
    const merged = { ...(res.data || {}), viewer_claims: res.data?.viewer_claims || [] }
    detail.value = merged
    demand.value = merged
  } catch (err) {
    error.value = (err as any)?.response?.data?.detail || '需求不存在或暂时无法访问'
  } finally {
    loading.value = false
  }
}

function openClaim() {
  if (!authState.token) {
    ElMessage.info('登录后即可认领，登录页可一键体验捐赠方')
    router.push({ path: '/login', query: { redirect: route.fullPath } })
    return
  }
  claimVisible.value = true
}

function openShip(c: any) {
  activeClaim.value = { ...c, demand_title: c.demand_title || demand.value?.title }
  shipVisible.value = true
}

function summaryMethod({ columns }: any) {
  return columns.map((_: any, idx: number) => {
    if (idx === 0) return '合计（混合单位参考）'
    if (idx === 2) return fmtNum(stats.value.claimed_qty)
    return ''
  })
}

async function shareLink() {
  try {
    await navigator.clipboard.writeText(window.location.href)
    ElMessage.success('需求链接已复制，可分享给身边的捐赠人')
  } catch {
    ElMessage.info(`分享链接：${window.location.href}`)
  }
}

onMounted(fetchDetail)
void toastError
</script>

<style scoped>
.detail-wrap {
  padding: 24px 0 20px;
}
.breadcrumb-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #687b82;
  font-size: 13px;
  margin-bottom: 16px;
}
.breadcrumb-bar a {
  color: #176b63;
  font-weight: 600;
}
.detail-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 28px 30px;
  margin-bottom: 18px;
  background: linear-gradient(135deg, #ffffff, #f3f9f7);
}
.detail-head h1 {
  margin: 0 0 14px;
  font-size: clamp(24px, 2.6vw, 34px);
  line-height: 1.3;
  letter-spacing: -0.03em;
}
.meta-line {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  font-size: 13px;
  color: #5d7279;
}
.meta-line span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.head-actions {
  display: flex;
  flex-shrink: 0;
  gap: 10px;
}
.left-col {
  min-width: 0;
}
.table-scroll {
  overflow-x: auto;
}
.section-mini-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.section-mini-head h3 {
  margin: 0;
  font-size: 18px;
}
.fs-11 { font-size: 11px; }
.fs-12 { font-size: 12px; }
.fs-15 { font-size: 15px; }
.mt-8 { margin-top: 8px; }
.ml-auto { margin-left: auto; }
.shrink-0 { flex-shrink: 0; }
.mr-4 { margin-right: 4px; }
.mr-6 { margin-right: 6px; }
.desc-block {
  margin-top: 20px;
}
.desc-block h4 {
  margin: 0 0 8px;
}
.desc-block p {
  margin: 0;
  color: #4c626a;
  line-height: 1.85;
  white-space: pre-wrap;
}
.log-comment {
  margin: 8px 0 0;
  padding: 8px 12px;
  background: #f5f8f8;
  border-radius: 8px;
  font-size: 12.5px;
  color: #4c626a;
}
.change-card {
  padding: 12px 14px;
  background: #f8fafa;
  border-radius: 12px;
  margin-bottom: 10px;
}
.change-card p {
  margin: 8px 0;
  font-size: 13px;
}
.evidence-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.evidence-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 13px 16px;
  border-radius: 12px;
  background: #f5f9f8;
  color: #29444d;
  font-weight: 600;
}
.evidence-item:hover {
  background: #eaf5f3;
}
.my-claim-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.my-claim-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #f7fafa;
}
.flex-1 { flex: 1; }
.shipment-feed {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.feed-item {
  display: flex;
  gap: 12px;
  padding: 14px;
  border-radius: 14px;
  background: #f7fafa;
  cursor: pointer;
}
.feed-item:hover {
  background: #eff7f5;
}
.feed-icon {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: #e8f5f1;
  color: #176b63;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.donate-card {
  border-radius: 24px;
  overflow: hidden;
  background: #fff;
  border: 1px solid rgba(20, 42, 51, 0.1);
  box-shadow: var(--shadow-lg);
}
.donate-top {
  padding: 24px;
  background: linear-gradient(140deg, #123c3a, #176b63);
  color: #fff;
}
.donate-eyebrow {
  font-size: 13px;
  color: rgba(255, 255, 255, 0.78);
  font-weight: 600;
}
.pill-dark {
  font-size: 11px;
  padding: 3px 9px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.14);
  color: #fff;
}
.big-rate {
  font-size: 54px;
  font-weight: 900;
  line-height: 1.1;
  margin-top: 14px;
  letter-spacing: -0.04em;
}
.big-rate-label {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.72);
  margin-top: 6px;
}
.gap-line {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.14);
  font-size: 12px;
  color: rgba(255, 255, 255, 0.78);
}
.gap-line strong {
  color: #ffc599;
  font-size: 19px;
}
.donate-body {
  padding: 20px 22px 22px;
}
.funnel-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
}
.funnel-heading span {
  font-size: 11px;
  color: #e9783d;
  font-weight: 600;
}
.funnel-grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 9px;
  margin-top: 10px;
}
.funnel-grid-2 > div {
  padding: 10px 12px;
  border-radius: 12px;
  background: #f5f8f8;
}
.funnel-grid-2 b {
  display: block;
  font-size: 22px;
  line-height: 1.2;
}
.funnel-grid-2 span {
  font-size: 11px;
  color: #687b82;
}
.funnel-grid-2 .warn-cell b { color: #d46b2e; }
.funnel-grid-2 .warn-cell { background: #fff5ed; }
.funnel-grid-2 .green-cell b { color: #176b63; }
.funnel-grid-2 .green-cell { background: #ecf8f4; }
.coverage-box {
  padding: 12px 14px;
  border-radius: 12px;
  background: #f7f9f9;
  border: 1px solid var(--line);
}
.intent-alerts {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.intent-row {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12px;
  color: #4f656d;
}
.intent-row .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
}
.saturation-alert {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff3e9;
  border: 1px solid rgba(233, 120, 61, 0.32);
}
.saturation-alert strong {
  font-size: 13px;
  color: #b74e17;
}
.saturation-alert p {
  margin: 6px 0 0;
  font-size: 12px;
  color: #8a5a3b;
}
.donate-main-btn {
  margin-top: 18px;
  height: 48px;
  font-size: 16px;
}
.ttl-tip {
  margin: 10px 0 0;
  font-size: 11px;
  color: #7a8b91;
  text-align: center;
  line-height: 1.55;
}
@media (max-width: 768px) {
  .detail-head { flex-direction: column; align-items: flex-start; padding: 20px; }
  .meta-line { gap: 8px; flex-direction: column; }
}
</style>
