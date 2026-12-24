<template>
  <article class="demand-card">
    <div class="cover" @click="goDetail">
      <img v-if="demand.image && !imgFailed" :src="demand.image" :alt="demand.title" loading="lazy" @error="imgFailed = true" />
      <div v-else class="cover-fallback">
        <el-icon :size="42"><FirstAidKit /></el-icon>
        <span>{{ firstCategory }}</span>
      </div>
      <div class="cover-top">
        <StatusTag :status="demand.urgency" kind="urgency" />
        <div class="flex gap-8">
          <span v-if="demand.is_proxy" class="pill proxy-pill">代报</span>
          <StatusTag :status="demand.status" />
        </div>
      </div>
      <div class="cover-bottom">
        <span><el-icon><Location /></el-icon>{{ demand.region || '灾区一线' }}</span>
        <span class="num">#{{ demand.code || demand.id }}</span>
      </div>
      <div v-if="isSaturation" class="saturation-tag">发运已覆盖 · 欢迎饱和增援</div>
    </div>

    <div class="body">
      <div class="event-line">{{ demand.event_title || '救灾专项需求' }} <span v-if="demand.org_name">· {{ demand.org_name }}</span></div>
      <h3 class="title" @click="goDetail">{{ demand.title }}</h3>

      <div class="meta-row">
        <span><el-icon><Clock /></el-icon>{{ remainText(demand.deadline) }}</span>
        <span><el-icon><Van /></el-icon>{{ deliveryModeLabel(demand.delivery_mode) }}</span>
      </div>

      <div class="funnel-box">
        <div class="funnel-title">
          <span>认领履约漏斗</span>
          <span class="text-muted fs-11">认领 ≠ 已捐</span>
        </div>
        <div class="funnel-pills">
          <span class="funnel-pill claim">认领 <b>{{ stats.total_claim_people ?? 0 }}</b> 人</span>
          <span class="funnel-pill unship">待发货 <b>{{ stats.unshipped_people ?? 0 }}</b> 人</span>
          <span class="funnel-pill waybill">已填运单 <b>{{ stats.waybill_people ?? 0 }}</b> 人</span>
          <span class="funnel-pill received">已到货 <b>{{ stats.received_people ?? 0 }}</b> 人</span>
        </div>
      </div>

      <div class="progress-block">
        <div class="progress-row">
          <span>实物到位率（已签收）</span>
          <strong>{{ fmtRate(receivedRate) }} · {{ fmtNum(stats.received_qty) }} / {{ fmtNum(stats.required_qty) }}</strong>
        </div>
        <el-progress :percentage="rateBar(receivedRate)" :show-text="false" :stroke-width="9" color="linear-gradient(90deg,#176b63,#2d8a6e)" />
        <div class="thin-bar-row mt-8">
          <div class="thin-bar"><span :style="{ width: rateBar(coverageRate) + '%' }"></span></div>
          <span class="coverage-text" :title="Number(coverageRate) > 100 ? '已填运单量超过批复需求量，含超额认领/饱和增援（比例不封顶），超出部分可由需求方统筹改配' : '已填运单量占批复需求量比例（仅填运单未揽收不计入实物到位）'">已填运单覆盖 {{ fmtRate(coverageRate) }}<template v-if="Number(coverageRate) > 100">（含增援）</template></span>
        </div>
      </div>

      <div class="intent-note">
        <span>待发货认领量 <b class="text-orange num">{{ fmtNum(stats.unshipped_claim_qty) }}</b>（意向占用）</span>
        <span v-if="stats.expired_count">超时释放 {{ stats.expired_count }} 单</span>
      </div>

      <div class="card-foot">
        <el-button link type="primary" @click="goDetail">查看缺口与物流<el-icon><ArrowRight /></el-icon></el-button>
        <el-button v-if="demand.status === 'PUBLISHED'" type="primary" class="btn-orange" round @click.stop="handleDonate">
          <el-icon class="mr-4"><Pointer /></el-icon>我要捐
        </el-button>
        <el-button v-else round disabled>{{ statusLabel(demand.status) }}</el-button>
      </div>
    </div>

    <ClaimDialog v-model="claimVisible" :demand="demand" @claimed="emit('changed')" />
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authState } from '../auth'
import { deliveryModeLabel, fmtNum, fmtRate, rateBar, remainText, statusLabel } from '../utils/format'
import StatusTag from './StatusTag.vue'
import ClaimDialog from './ClaimDialog.vue'

const props = defineProps<{ demand: any }>()
const emit = defineEmits<{ changed: [] }>()
const router = useRouter()
const route = useRoute()
const imgFailed = ref(false)
const claimVisible = ref(false)

const stats = computed(() => {
  const s = props.demand.stats || {}
  if (s.required_qty !== undefined) return s
  const items = props.demand.items || []
  const sum = (k: string) => items.reduce((acc: number, it: any) => acc + Number(it[k] || 0), 0)
  const required = sum('approved_qty') || sum('requested_qty')
  const received = sum('received_qty')
  return {
    ...s,
    required_qty: required,
    received_qty: received,
    remaining_gap_qty: Math.max(0, required - received),
    unshipped_claim_qty: Math.max(0, sum('claimed_qty') - sum('waybill_qty')),
    fulfillment_rate: required ? (received / required) * 100 : 0,
    shipment_coverage_rate: required ? (sum('waybill_qty') / required) * 100 : 0,
  }
})

const receivedRate = computed(() =>
  stats.value.fulfillment_rate !== undefined
    ? stats.value.fulfillment_rate
    : stats.value.required_qty
      ? (Number(stats.value.received_qty || 0) / stats.value.required_qty) * 100
      : 0,
)
const coverageRate = computed(() => stats.value.shipment_coverage_rate || 0)
const isSaturation = computed(() => Number(coverageRate.value) >= 100)
const firstCategory = computed(() => props.demand.category_summary || props.demand.items?.[0]?.category || '救灾急需物资')

function goDetail() {
  router.push(`/demands/${props.demand.id}`)
}

function handleDonate() {
  if (!authState.token) {
    ElMessage.info('请先登录后认领，登录页支持六种身份一键体验')
    router.push({ path: '/login', query: { redirect: `/demands/${props.demand.id}` } })
    return
  }
  claimVisible.value = true
}
</script>

<style scoped>
.demand-card {
  display: flex;
  flex-direction: column;
  border-radius: 22px;
  overflow: hidden;
  background: #fff;
  border: 1px solid rgba(20, 42, 51, 0.08);
  box-shadow: 0 6px 20px -12px rgba(20, 42, 51, 0.12), 0 1px 3px rgba(20, 42, 51, 0.04);
  transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
}
.demand-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 22px 42px -18px rgba(18, 60, 58, 0.24), 0 6px 16px -10px rgba(20, 42, 51, 0.1);
  border-color: rgba(23, 107, 99, 0.22);
}
.cover {
  position: relative;
  height: 158px;
  background: linear-gradient(135deg, #123c3a, #1d746a);
  cursor: pointer;
  overflow: hidden;
}
.cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.45s ease;
}
.demand-card:hover .cover img {
  transform: scale(1.04);
}
.cover::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(10, 32, 35, 0.32) 0%, transparent 36%, rgba(10, 32, 35, 0.55) 100%);
  pointer-events: none;
}
.cover-fallback {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: rgba(255, 255, 255, 0.88);
  background:
    radial-gradient(circle at 80% 20%, rgba(233, 120, 61, 0.45), transparent 35%),
    linear-gradient(135deg, #123c3a, #176b63);
}
.cover-fallback span {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.06em;
}
.cover-top {
  position: absolute;
  z-index: 2;
  top: 12px;
  left: 12px;
  right: 12px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.proxy-pill {
  background: rgba(255, 255, 255, 0.92);
  color: #176b63;
}
.cover-bottom {
  position: absolute;
  z-index: 2;
  bottom: 10px;
  left: 14px;
  right: 14px;
  display: flex;
  justify-content: space-between;
  color: rgba(255, 255, 255, 0.92);
  font-size: 12px;
}
.cover-bottom span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.saturation-tag {
  position: absolute;
  z-index: 3;
  top: 48px;
  left: 12px;
  padding: 3px 9px;
  border-radius: 99px;
  font-size: 11px;
  font-weight: 700;
  color: #fff;
  background: rgba(233, 120, 61, 0.92);
  box-shadow: 0 4px 10px rgba(0, 0, 0, 0.18);
}
.body {
  padding: 16px 18px 18px;
  display: flex;
  flex-direction: column;
  flex: 1;
}
.event-line {
  font-size: 12px;
  color: #176b63;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.title {
  margin: 6px 0 10px;
  font-size: 17px;
  line-height: 1.42;
  font-weight: 800;
  color: #142a33;
  cursor: pointer;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 48px;
}
.title:hover {
  color: #176b63;
}
.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12px;
  color: #687b82;
  margin-bottom: 12px;
}
.meta-row span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.funnel-pills {
  display: grid !important;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px !important;
}
.funnel-pill {
  justify-content: space-between;
  white-space: nowrap;
}
.funnel-box {
  background: #f7f9f9;
  border-radius: 13px;
  padding: 10px 11px;
  border: 1px solid rgba(20, 42, 51, 0.05);
}
.funnel-title {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  color: #53686f;
  margin-bottom: 7px;
}
.fs-11 { font-size: 11px; }
.progress-block {
  margin-top: 12px;
}
.thin-bar-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.thin-bar-row .thin-bar {
  flex: 1;
}
.coverage-text {
  font-size: 11px;
  color: #6b7f86;
  white-space: nowrap;
}
.intent-note {
  margin-top: 10px;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px;
  font-size: 11px;
  color: #6b7f86;
}
.card-foot {
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px dashed rgba(20, 42, 51, 0.1);
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.mr-4 { margin-right: 4px; }
</style>
