<template>
  <el-dialog :model-value="modelValue" title="认领救灾物资" width="660px" :close-on-click-modal="false" @update:model-value="emit('update:modelValue', $event)" @open="initForm">
    <template v-if="demand">
      <div class="claim-head">
        <div>
          <div class="text-muted fs-12">{{ demand.event_title }} · {{ demand.region }}</div>
          <h3>{{ demand.title }}</h3>
        </div>
        <span class="pill pill-orange">{{ demand.claim_ttl_hours || 24 }} 小时填单时限</span>
      </div>

      <div class="notice-strip warning mt-16">
        <el-icon color="#e9783d" size="20" class="shrink-0"><WarningFilled /></el-icon>
        <div>
          <strong>提交认领仅代表捐赠意向，需在默认 {{ demand.claim_ttl_hours || 24 }} 小时内填写有效运单号；超时自动释放且不记为已捐。</strong>
          <div class="mt-8 fs-12">认领人数和认领数量不会计入实物到位进度，只有物流运单与签收后才会更新履约数据。</div>
        </div>
      </div>

      <el-alert
        v-if="Number(stats.shipment_coverage_rate || 0) >= 100"
        type="warning"
        :closable="false"
        show-icon
        class="mt-12"
        title="在途与已发运已覆盖需求，仍欢迎饱和增援"
        description="提交饱和增援前将进行二次确认，需求方将统筹调配或联系改配。"
      />

      <div class="section-mini-title">选择捐赠物资与数量 <span>（合计 {{ totalQty }} 件/单位）</span></div>
      <div class="claim-items">
        <div v-for="item in demand.items || []" :key="item.id" class="claim-item-row">
          <div class="item-info">
            <div class="item-name">{{ item.item_name }} <span>{{ item.spec || '' }}</span></div>
            <div class="item-meta">
              批复 {{ fmtNum(item.approved_qty || item.requested_qty) }}{{ item.unit }} ·
              未认领缺口 <strong class="text-green">{{ fmtNum(item.remaining_unclaimed_qty) }}{{ item.unit }}</strong>
            </div>
            <div class="item-sub">已签收 {{ fmtNum(item.received_qty) }}{{ item.unit }} · 在途 {{ fmtNum(item.in_transit_qty) }}{{ item.unit }}</div>
          </div>
          <div class="item-qty">
            <el-input-number v-model="qtyMap[item.id]" :min="0" :step="1" step-strictly controls-position="right" style="width: 132px" />
            <span class="unit">{{ item.unit }}</span>
          </div>
        </div>
      </div>

      <el-form label-position="top" class="mt-16">
        <div class="form-2col">
          <el-form-item label="预计发货用时（小时）">
            <el-select v-model="form.expected_ship_hours" class="w-full">
              <el-option :value="4" label="4 小时内（现货即发）" />
              <el-option :value="8" label="8 小时内" />
              <el-option :value="12" label="12 小时内" />
              <el-option :value="24" label="24 小时内（默认推荐）" />
              <el-option :value="36" label="36 小时内（需尽快协调）" />
            </el-select>
          </el-form-item>
          <el-form-item label="捐赠人展示方式">
            <div class="anon-box">
              <el-switch v-model="form.anonymous" active-text="匿名捐赠" inactive-text="公开姓名" />
            </div>
          </el-form-item>
        </div>
        <el-form-item label="给需求方的留言 / 货源说明（选填）">
          <el-input v-model="form.message" type="textarea" :rows="2" maxlength="200" show-word-limit placeholder="例如：本地仓现货，今晚可由顺丰揽收；外包装已做防水处理。" />
        </el-form-item>
      </el-form>
    </template>

    <template #footer>
      <div class="footer-bar">
        <span class="text-muted fs-12">认领后可立即填运单，也可稍后在“我的捐助”操作</span>
        <div>
          <el-button @click="emit('update:modelValue', false)">取消</el-button>
          <el-button type="primary" class="btn-orange" size="large" :loading="submitting" :disabled="!totalQty" @click="submitClaim">
            确认认领 {{ totalQty > 0 ? `(${totalQty})` : '' }}
          </el-button>
        </div>
      </div>
    </template>

    <ShipDialog v-model="shipVisible" :claim="createdClaim" @success="onShipSuccess" />
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { http, toastError } from '../api'
import { fmtNum } from '../utils/format'
import ShipDialog from './ShipDialog.vue'

const props = defineProps<{ modelValue: boolean; demand: any }>()
const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  claimed: [claim: any]
}>()

const router = useRouter()
const qtyMap = reactive<Record<string, number>>({})
const submitting = ref(false)
const shipVisible = ref(false)
const createdClaim = ref<any>(null)
const form = reactive({ expected_ship_hours: 24, message: '', anonymous: false })

const stats = computed(() => props.demand?.stats || {})

const totalQty = computed(() => Object.values(qtyMap).reduce((sum, v) => sum + (Number(v) || 0), 0))

function initForm() {
  Object.keys(qtyMap).forEach((k) => delete qtyMap[k])
  for (const item of props.demand?.items || []) {
    const gap = Number(item.remaining_unclaimed_qty || 0)
    qtyMap[item.id] = gap > 0 ? Math.min(gap, 10) : 0
  }
  form.expected_ship_hours = 24
  form.message = ''
  form.anonymous = false
}

async function submitClaim() {
  if (!props.demand?.id || totalQty.value <= 0) return
  const coverage = Number(stats.value.shipment_coverage_rate || 0)
  if (coverage >= 100) {
    try {
      await ElMessageBox.confirm(
        '当前在途与已发运已覆盖需求。继续提交将构成“饱和增援”，需求方将统筹调配或联系您改配到其他需求。是否继续认领？',
        '饱和增援二次确认',
        { type: 'warning', confirmButtonText: '确认饱和增援', cancelButtonText: '暂不提交' },
      )
    } catch {
      return
    }
  }
  const items = (props.demand.items || [])
    .filter((it: any) => Number(qtyMap[it.id] || 0) > 0)
    .map((it: any) => ({ item_id: it.id, qty: Number(qtyMap[it.id]) }))
  submitting.value = true
  try {
    const res = await http.post(`/demands/${props.demand.id}/claim`, {
      items,
      expected_ship_hours: form.expected_ship_hours,
      message: form.message,
      anonymous: form.anonymous,
    })
    createdClaim.value = {
      ...res.data,
      demand_title: res.data?.demand_title || props.demand.title,
      items: res.data?.items?.length
        ? res.data.items
        : items.map((i: any) => ({
            item_name: (props.demand.items || []).find((d: any) => d.id === i.item_id)?.item_name || '物资',
            qty: i.qty,
            unit: (props.demand.items || []).find((d: any) => d.id === i.item_id)?.unit || '',
          })),
    }
    emit('claimed', createdClaim.value)
    emit('update:modelValue', false)
    try {
      await ElMessageBox.confirm(
        `认领意向已提交（单号 ${createdClaim.value.code || '已生成'}）。请在 ${props.demand.claim_ttl_hours || 24} 小时内填写有效运单号，超时将自动释放且不记为已捐。`,
        '认领成功 · 下一步填写运单',
        { type: 'success', confirmButtonText: '立即填写运单', cancelButtonText: '稍后到我的捐助填写' },
      )
      shipVisible.value = true
    } catch {
      router.push('/my/donations')
    }
  } catch (err) {
    toastError(err, '提交认领失败')
  } finally {
    submitting.value = false
  }
}

function onShipSuccess() {
  ElMessage.success('已同步至“我的捐助”，可在物流查询中追踪轨迹')
}
</script>

<style scoped>
.claim-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}
.claim-head h3 {
  margin: 4px 0 0;
  font-size: 20px;
  color: #142a33;
}
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
.section-mini-title {
  margin-top: 18px;
  margin-bottom: 10px;
  font-weight: 800;
  font-size: 14px;
}
.section-mini-title span {
  font-weight: 500;
  color: #687b82;
  font-size: 12px;
}
.claim-items {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 300px;
  overflow-y: auto;
}
.claim-item-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 14px;
  border: 1px solid rgba(20, 42, 51, 0.09);
  border-radius: 14px;
  background: #fbfdfd;
}
.item-name {
  font-weight: 700;
  color: #142a33;
}
.item-name span {
  font-weight: 400;
  color: #687b82;
  font-size: 12px;
  margin-left: 4px;
}
.item-meta {
  font-size: 12px;
  color: #4f656d;
  margin-top: 4px;
}
.item-sub {
  font-size: 11px;
  color: #849399;
  margin-top: 2px;
}
.item-qty {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}
.item-qty .unit {
  font-size: 12px;
  color: #687b82;
  min-width: 20px;
}
.form-2col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.anon-box {
  height: 32px;
  display: flex;
  align-items: center;
}
.footer-bar {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
@media (max-width: 640px) {
  .claim-item-row {
    flex-direction: column;
    align-items: flex-start;
  }
  .footer-bar {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
