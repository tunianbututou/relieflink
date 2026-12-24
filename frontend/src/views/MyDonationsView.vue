<template>
  <div>
    <PublicHeader />

    <section class="page-hero">
      <div class="page-container">
        <div class="flex-between flex-wrap gap-20">
          <div>
            <div class="section-eyebrow">My Donations</div>
            <h1>我的捐助</h1>
            <p>{{ authState.user?.name }}，及时填写运单号让认领变成真实发运。只有签收后的物资才会生成荣誉证书。</p>
          </div>
          <div class="flex-center gap-10 flex-wrap">
            <el-button round @click="router.push('/achievements')">查验证书</el-button>
            <el-button type="primary" round class="btn-orange" @click="router.push('/demands')">继续认领需求</el-button>
          </div>
        </div>
      </div>
    </section>

    <div class="page-container donations-body">
      <div class="kpi-grid">
        <div class="stat-card accent-orange" :class="{ 'cursor-pointer': true }" @click="tab = 'PENDING_SHIPMENT'">
          <div class="stat-card-top"><span class="stat-label">待填运单 · 倒计时中</span><span class="stat-icon orange"><Timer /></span></div>
          <div class="stat-value num text-orange">{{ statusCount.PENDING_SHIPMENT }}<small>笔</small></div>
          <div class="stat-foot"><span>需尽快填写有效快递单号</span><span class="pill pill-orange">优先处理</span></div>
        </div>
        <div class="stat-card">
          <div class="stat-card-top"><span class="stat-label">已填运单（待揽收/在途）</span><span class="stat-icon blue"><Van /></span></div>
          <div class="stat-value num" style="color:#2d6da3">{{ statusCount.SHIPPED }}<small>笔</small></div>
          <div class="stat-foot"><span>揽收扫描后进入实际在途</span><span class="pill">已填运单</span></div>
        </div>
        <div class="stat-card accent-dark">
          <div class="stat-card-top"><span class="stat-label">已到货签收</span><span class="stat-icon"><CircleCheckFilled /></span></div>
          <div class="stat-value num">{{ statusCount.RECEIVED }}<small>笔</small></div>
          <div class="stat-foot"><span>真实履约达成，可领取证书</span><el-icon><Trophy /></el-icon></div>
        </div>
        <div class="stat-card">
          <div class="stat-card-top"><span class="stat-label">超时释放 / 已取消</span><span class="stat-icon"><RefreshLeft /></span></div>
          <div class="stat-value num">{{ statusCount.ENDED }}<small>笔</small></div>
          <div class="stat-foot"><span>不计入已捐与签收记录</span><span class="pill">已结束</span></div>
        </div>
      </div>

      <div class="notice-strip warning mt-20">
        <el-icon color="#e9783d" size="20" class="shrink-0"><BellFilled /></el-icon>
        <div><strong>倒计时提醒：</strong>认领后默认 24 小时内需填写有效运单号，可延长一次或主动取消。超时将自动释放且不计为已捐；若提交运单时提示已超时，请重新发起认领。</div>
      </div>

      <div class="panel mt-20 list-panel">
        <el-tabs v-model="tab">
          <el-tab-pane :label="`全部 (${list.length})`" name="all" />
          <el-tab-pane :label="`待填运单 (${statusCount.PENDING_SHIPMENT})`" name="PENDING_SHIPMENT" />
          <el-tab-pane :label="`已填运单 (${statusCount.SHIPPED})`" name="SHIPPED" />
          <el-tab-pane :label="`已签收 (${statusCount.RECEIVED})`" name="RECEIVED" />
          <el-tab-pane :label="`已结束 (${statusCount.ENDED})`" name="ENDED" />
        </el-tabs>

        <div v-if="loading" class="py-20"><el-skeleton :rows="4" animated /></div>
        <div v-else class="claim-card-list">
          <div v-for="c in filteredList" :key="c.id" class="donation-item" :class="{ urgent: c.status === 'PENDING_SHIPMENT' && cd(c).urgent }">
            <div class="item-main">
              <div class="flex-center gap-8 flex-wrap">
                <StatusTag :status="c.status" kind="claim" />
                <StatusTag v-if="c.status === 'SHIPPED' && c.shipment_status" :status="c.shipment_status" kind="shipment" />
                <span class="claim-code num">{{ c.code }}</span>
                <span v-if="c.anonymous" class="pill">匿名捐赠</span>
                <span v-if="c.extended" class="pill pill-warn">已延期一次</span>
              </div>
              <h3>{{ c.demand_title || '救灾物资需求' }}</h3>
              <div class="item-summary">{{ (c.items || []).map((i: any) => `${i.item_name} × ${i.qty}${i.unit || ''}`).join('、') }}</div>
              <div class="item-meta-row">
                <span>创建于 {{ fmtTime(c.created_at) }}</span>
                <span v-if="c.waybill_no">承运商：{{ c.carrier || '物流' }} · 单号 <b class="num">{{ c.waybill_no }}</b></span>
                <span v-if="c.message" class="message-text">留言：{{ c.message }}</span>
              </div>

              <div v-if="c.status === 'PENDING_SHIPMENT'" class="countdown-banner" :class="{ urgent: cd(c).urgent, expired: cd(c).expired }">
                <el-icon :size="20"><Clock /></el-icon>
                <div>
                  <strong>{{ cd(c).expired ? '认领时限已到（以系统释放结果为准）' : `距填单截止还剩 ${cd(c).text}` }}</strong>
                  <span>截止时间 {{ fmtTime(c.expires_at) }} · 意向占用尚未计入实物到位</span>
                </div>
              </div>
            </div>

            <div class="item-actions">
              <template v-if="c.status === 'PENDING_SHIPMENT'">
                <el-button round type="primary" class="btn-orange" :icon="Promotion" @click="shipClaim = c; shipVisible = true">立即填运单</el-button>
                <el-button round plain type="warning" :disabled="c.extended" @click="extendClaim(c)">{{ c.extended ? '已延期一次' : '延长时限' }}</el-button>
                <el-button link type="danger" @click="cancelClaim(c)">取消认领</el-button>
              </template>
              <template v-else-if="c.status === 'SHIPPED'">
                <el-button type="primary" plain @click="openTrack(c)"><el-icon class="mr-4"><Van /></el-icon>查看物流轨迹</el-button>
                <el-button link @click="router.push({ path: '/track', query: { tracking_no: c.waybill_no } })">公开查询页</el-button>
              </template>
              <template v-else-if="c.status === 'RECEIVED'">
                <el-button type="success" round @click="openCertificate(c)"><el-icon class="mr-4"><Medal /></el-icon>查看 / 下载证书</el-button>
                <el-button link type="primary" @click="router.push(`/demands/${c.demand_id}`)">查看需求履约</el-button>
              </template>
              <template v-else>
                <span class="text-muted fs-12">认领意向已结束，未计入已捐</span>
                <el-button link type="primary" @click="router.push(`/demands/${c.demand_id}`)">重新发起认领</el-button>
              </template>
            </div>
          </div>
          <el-empty v-if="!filteredList.length" description="当前分类下暂无捐助记录，去需求大厅挑选一项急需物资吧" :image-size="80">
            <el-button type="primary" round @click="router.push('/demands')">去需求大厅</el-button>
          </el-empty>
        </div>
      </div>
    </div>

    <ShipDialog v-model="shipVisible" :claim="shipClaim" @success="fetchClaims" />

    <el-drawer v-model="trackDrawer" title="运单实时轨迹" size="620px">
      <div v-loading="trackLoading">
        <ShipmentTimeline v-if="trackShipment" :shipment="trackShipment" />
        <el-empty v-else description="暂未查询到完整轨迹，可稍后刷新或前往物流查询页" />
      </div>
    </el-drawer>

    <el-dialog v-model="certDialog" title="捐赠荣誉证书" width="720px">
      <div v-if="activeCert" class="cert-paper">
        <div class="flex-between mb-16">
          <span class="pill pill-green">已核验签收存证</span>
          <span class="num fs-12 text-muted">{{ activeCert.cert_no }}</span>
        </div>
        <h2 class="cert-dialog-title">{{ activeCert.title || '公益捐赠荣誉证书' }}</h2>
        <div class="cert-dialog-to">致 {{ authState.user?.name }}</div>
        <p class="cert-dialog-text">感谢您以实际行动回应社会急需，您捐赠的物资已完成签收。特发此证，以兹证明与感谢。</p>
        <div class="cert-detail">
          <strong>{{ activeCert.demand_title }}</strong>
          <p>{{ activeCert.summary }}</p>
        </div>
        <div class="flex-between fs-12 text-muted flex-wrap gap-8 mt-16">
          <span>签发日期：{{ fmtTime(activeCert.issued_at, false) }}</span>
          <span>查验编码：{{ activeCert.verify_code }}</span>
        </div>
      </div>
      <el-empty v-else description="证书尚未生成，签收核对完成后将自动发放" />
      <template #footer>
        <el-button @click="router.push('/achievements?cert_no=' + encodeURIComponent(activeCert?.cert_no || ''))">公开查验</el-button>
        <el-button v-if="activeCert" type="primary" @click="downloadActiveCert">下载 PDF 证书</el-button>
      </template>
    </el-dialog>

    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Promotion } from '@element-plus/icons-vue'
import { http, toastError } from '../api'
import { authState } from '../auth'
import { countdownInfo, fmtTime } from '../utils/format'
import { downloadCertificatePdf } from '../utils/certificatePdf'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import StatusTag from '../components/StatusTag.vue'
import ShipDialog from '../components/ShipDialog.vue'
import ShipmentTimeline from '../components/ShipmentTimeline.vue'

const route = useRoute()
const router = useRouter()
const list = ref<any[]>([])
const loading = ref(true)
const tab = ref('all')
const nowTick = ref(Date.now())
const shipVisible = ref(false)
const shipClaim = ref<any>(null)
const trackDrawer = ref(false)
const trackLoading = ref(false)
const trackShipment = ref<any>(null)
const certDialog = ref(false)
const activeCert = ref<any>(null)
let timer: any = null
let autoOpened = false

const statusCount = computed(() => ({
  PENDING_SHIPMENT: list.value.filter((c) => c.status === 'PENDING_SHIPMENT').length,
  SHIPPED: list.value.filter((c) => c.status === 'SHIPPED').length,
  RECEIVED: list.value.filter((c) => c.status === 'RECEIVED').length,
  ENDED: list.value.filter((c) => ['EXPIRED', 'CANCELLED'].includes(c.status)).length,
}))

const filteredList = computed(() => {
  if (tab.value === 'all') return list.value
  if (tab.value === 'ENDED') return list.value.filter((c) => ['EXPIRED', 'CANCELLED'].includes(c.status))
  return list.value.filter((c) => c.status === tab.value)
})

function cd(c: any) {
  void nowTick.value
  return countdownInfo(c.expires_at, c.remaining_hours)
}

async function fetchClaims() {
  loading.value = true
  try {
    const res = await http.get('/claims', { params: { mine: true } })
    list.value = Array.isArray(res.data) ? res.data : []
    if (!autoOpened && route.query.ship) {
      const target = list.value.find((c) => String(c.id) === String(route.query.ship) && c.status === 'PENDING_SHIPMENT')
      if (target) {
        shipClaim.value = target
        shipVisible.value = true
        tab.value = 'PENDING_SHIPMENT'
      }
      autoOpened = true
    }
  } catch (err) {
    toastError(err, '加载我的捐助失败')
  } finally {
    loading.value = false
  }
}

async function extendClaim(c: any) {
  try {
    const { value } = await ElMessageBox.prompt('每笔认领支持延期一次。请简要说明调货或物流调度原因，方便需求方判断。', '申请延长填单时限', {
      inputValue: '货源正在协调装车，申请延长填单时间',
      inputValidator: (v: string) => Boolean(v && v.trim()) || '请填写延期原因',
      confirmButtonText: '确认申请延期',
    })
    await http.post(`/claims/${c.id}/extend`, { reason: value.trim() })
    ElMessage.success('延期申请已处理，请留意新的截止时间')
    fetchClaims()
  } catch (err: any) {
    if (err === 'cancel' || err === 'close') return
    toastError(err, '延期失败，可能已延期过或认领已超时')
  }
}

async function cancelClaim(c: any) {
  try {
    const { value } = await ElMessageBox.prompt('取消后认领意向将立即释放，且不会记为已捐。请填写取消原因：', '取消认领', {
      inputValue: '货源临时调整，主动取消认领',
      inputValidator: (v: string) => Boolean(v && v.trim()) || '请填写取消原因',
      type: 'warning',
    })
    await http.post(`/claims/${c.id}/cancel`, { reason: value.trim() })
    ElMessage.success('认领已取消并释放意向占用')
    fetchClaims()
  } catch (err: any) {
    if (err === 'cancel' || err === 'close') return
    toastError(err, '取消失败')
  }
}

async function openTrack(c: any) {
  trackDrawer.value = true
  trackLoading.value = true
  trackShipment.value = null
  try {
    if (c.shipment_id) {
      const res = await http.get(`/shipments/${c.shipment_id}`)
      trackShipment.value = res.data
    } else if (c.waybill_no) {
      const res = await http.get('/track', { params: { tracking_no: c.waybill_no } })
      trackShipment.value = Array.isArray(res.data) ? res.data[0] : res.data
    }
  } catch (err) {
    toastError(err, '获取物流轨迹失败')
  } finally {
    trackLoading.value = false
  }
}

async function openCertificate(c: any) {
  try {
    const res = await http.get('/achievements/me')
    const certs = res.data?.certificates || []
    activeCert.value = certs.find((cert: any) => cert.demand_title === c.demand_title) || certs[0] || null
    certDialog.value = true
  } catch (err) {
    toastError(err, '证书信息加载失败')
  }
}

function downloadActiveCert() {
  downloadCertificatePdf(activeCert.value, authState.user?.name || '爱心捐赠人')
  ElMessage.success('PDF 证书已下载')
}

onMounted(() => {
  fetchClaims()
  timer = setInterval(() => (nowTick.value = Date.now()), 30000)
})
onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.donations-body {
  padding: 28px 0 20px;
}
.cursor-pointer { cursor: pointer; }
.list-panel {
  min-height: 420px;
}
.claim-card-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.donation-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  padding: 20px 22px;
  border-radius: 18px;
  border: 1px solid rgba(20, 42, 51, 0.09);
  background: linear-gradient(135deg, #ffffff, #fbfdfd);
  transition: box-shadow 0.2s ease;
}
.donation-item:hover {
  box-shadow: var(--shadow-md);
}
.donation-item.urgent {
  border-color: rgba(233, 120, 61, 0.36);
  background: linear-gradient(135deg, #fffaf6, #fff);
}
.item-main {
  flex: 1;
  min-width: 0;
}
.claim-code {
  font-size: 12px;
  color: #7a8b91;
}
.donation-item h3 {
  margin: 10px 0 6px;
  font-size: 18px;
}
.item-summary {
  font-size: 14px;
  color: #29444d;
  font-weight: 600;
}
.item-meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 8px;
  font-size: 12px;
  color: #7a8b91;
}
.message-text {
  color: #5d7279;
}
.countdown-banner {
  margin-top: 14px;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 12px;
  background: #fff5ec;
  color: #9b5c22;
}
.countdown-banner strong {
  display: block;
  font-size: 14px;
}
.countdown-banner span {
  display: block;
  font-size: 11px;
  opacity: 0.85;
}
.countdown-banner.urgent {
  background: #ffe7d8;
  color: #c44c17;
  animation: pulseGlow 2s infinite;
}
.countdown-banner.expired {
  background: #f1f3f4;
  color: #6b7f86;
  animation: none;
}
@keyframes pulseGlow {
  0%, 100% { box-shadow: 0 0 0 0 rgba(233, 120, 61, 0.2); }
  50% { box-shadow: 0 0 0 6px rgba(233, 120, 61, 0); }
}
.item-actions {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 8px;
  width: 176px;
  min-width: 176px;
  flex-shrink: 0;
}
.item-actions .el-button + .el-button {
  margin-left: 0;
}
.mr-4 { margin-right: 4px; }
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
.cert-dialog-title {
  margin: 12px 0;
  font-family: 'Songti SC', serif;
  font-size: 30px;
  text-align: center;
  color: #123c3a;
}
.cert-dialog-to {
  text-align: center;
  font-weight: 800;
  color: #176b63;
  font-size: 18px;
}
.cert-dialog-text {
  text-align: center;
  color: #4c626a;
  font-size: 13px;
  margin: 14px auto;
  max-width: 520px;
}
.cert-detail {
  background: rgba(255, 247, 237, 0.9);
  border-radius: 12px;
  padding: 12px 16px;
  text-align: center;
}
.cert-detail p {
  margin: 4px 0 0;
  font-size: 12px;
  color: #6c6359;
}
@media (max-width: 760px) {
  .donation-item { flex-direction: column; align-items: stretch; }
  .item-actions { flex-direction: row; flex-wrap: wrap; }
}
</style>
