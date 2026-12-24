<template>
  <div>
    <PublicHeader />

    <section class="track-hero">
      <div class="page-container">
        <div class="track-hero-inner">
          <div class="track-badge"><el-icon><Van /></el-icon>无需登录 · 公开运单轨迹查验</div>
          <h1>物流查询</h1>
          <p>输入完整运单号，查看从捐赠发出、干线运输到仓库或安置点签收的每一个真实节点。</p>
          <form class="search-box" @submit.prevent="search">
            <el-input v-model="keyword" size="large" clearable placeholder="请输入完整快递 / 货运单号，如 SF168825900123" :prefix-icon="Search" class="track-input" />
            <el-button type="primary" size="large" class="btn-orange search-btn" native-type="submit" :loading="loading">查询轨迹</el-button>
          </form>
          <div class="sample-row">
            <span>示例单号（点击即查）：</span>
            <button v-for="code in samples" :key="code" type="button" class="sample-chip" @click="useSample(code)">{{ code }}</button>
          </div>
        </div>
      </div>
    </section>

    <div class="page-container track-body">
      <div v-if="loading" class="panel"><el-skeleton :rows="6" animated /></div>

      <template v-else-if="results.length">
        <div class="flex-between flex-wrap gap-12 mb-16">
          <h3 class="m-0">查询到 {{ results.length }} 条运单记录</h3>
          <span class="text-muted fs-12">轨迹信息来自物流同步与现场责任人录入，签收后更新实物进度</span>
        </div>
        <div v-for="(item, idx) in results" :key="item.id || idx" class="panel shipment-result mb-20">
          <div class="result-head">
            <div>
              <div class="flex-center gap-10 flex-wrap">
                <strong class="tracking-title num">{{ item.tracking_no }}</strong>
                <el-button link size="small" type="primary" @click="copyNo(item.tracking_no)">复制单号</el-button>
                <StatusTag :status="item.status" kind="shipment" />
                <span class="pill">{{ item.delivery_mode === 'DIRECT' ? '直送现场' : '救灾仓库集散' }}</span>
              </div>
              <div class="text-muted fs-13 mt-8">关联需求：{{ item.demand_title || '—' }}<span v-if="item.event_title"> · {{ item.event_title }}</span> · 捐赠人 {{ item.donor_name || '爱心人士' }}</div>
            </div>
            <div v-if="item.signed_at" class="signed-stamp">已签收<br /><small>{{ fmtTime(item.signed_at, false) }}</small></div>
          </div>
          <ShipmentTimeline :shipment="item" />
        </div>
      </template>

      <div v-else-if="searched" class="panel empty-panel">
        <el-result icon="info" title="未查询到该运单的公开轨迹" sub-title="请确认输入的是完整运单号（脱敏号码无法检索）。运单刚提交时可能尚未生成首个揽收节点。">
          <template #extra>
            <el-button type="primary" plain @click="keyword = ''; results = []; searched = false">重新输入</el-button>
            <el-button @click="router.push('/demands')">浏览急需需求</el-button>
          </template>
        </el-result>
      </div>

      <div v-else class="grid-3 guide-grid">
        <div class="panel guide-card">
          <span class="guide-num">01</span>
          <h4>节点实时串联</h4>
          <p>揽收、干线中转、到达集散点、派送与签收节点按时间轴排列，异常状态单独标红提醒。</p>
        </div>
        <div class="panel guide-card">
          <span class="guide-num">02</span>
          <h4>签收同步库存</h4>
          <p>仓库责任人确认入库或现场签收后，关联需求的“已签收实物”与“实物到位率”才会增加。</p>
        </div>
        <div class="panel guide-card">
          <span class="guide-num">03</span>
          <h4>隐私脱敏保护</h4>
          <p>公开详情中的手机号与非本人关联单号默认脱敏展示，完整物流轨迹可通过完整运单号查验。</p>
        </div>
      </div>
    </div>

    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { http, toastError } from '../api'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import ShipmentTimeline from '../components/ShipmentTimeline.vue'
import StatusTag from '../components/StatusTag.vue'
import { fmtTime } from '../utils/format'

const route = useRoute()
const router = useRouter()
const keyword = ref(String(route.query.tracking_no || ''))
const samples = ref(['SF168825900123', 'JDVA003928171', 'YT482019375600'])
const results = ref<any[]>([])
const loading = ref(false)
const searched = ref(false)

async function search() {
  const q = keyword.value.trim()
  if (!q) {
    ElMessage.warning('请输入要查询的运单号')
    return
  }
  loading.value = true
  searched.value = true
  try {
    const res = await http.get('/track', { params: { tracking_no: q } })
    results.value = Array.isArray(res.data) ? res.data : res.data ? [res.data] : []
    if (route.query.tracking_no !== q) router.replace({ path: '/track', query: { tracking_no: q } })
  } catch (err) {
    results.value = []
    toastError(err, '物流查询失败')
  } finally {
    loading.value = false
  }
}

function useSample(code: string) {
  keyword.value = code
  search()
}

async function copyNo(no: string) {
  try {
    await navigator.clipboard.writeText(no)
    ElMessage.success('运单号已复制')
  } catch {
    ElMessage.info(no)
  }
}

watch(() => route.query.tracking_no, (val) => {
  if (val && String(val) !== keyword.value) {
    keyword.value = String(val)
    search()
  }
})

onMounted(async () => {
  try {
    const res = await http.get('/track/samples')
    const nos = Array.isArray(res.data?.tracking_nos) ? res.data.tracking_nos.filter((n: any) => typeof n === 'string' && n.length >= 6) : []
    if (nos.length) {
      samples.value = nos.slice(0, 4)
    }
  } catch {
    // 示例单号接口不可用时保留静态兜底文案
  }
  if (keyword.value) search()
})
</script>

<style scoped>
.track-hero {
  padding: 62px 0 76px;
  background:
    radial-gradient(circle at 85% 10%, rgba(233, 120, 61, 0.2), transparent 30%),
    radial-gradient(circle at 10% 0%, rgba(56, 181, 153, 0.22), transparent 34%),
    linear-gradient(130deg, #0f3030, #123c3a 55%, #176b63);
  color: #fff;
}
.track-hero-inner {
  max-width: 940px;
  margin: 0 auto;
  text-align: center;
}
.track-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 13px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.18);
  font-size: 12px;
  color: #c9f3e8;
}
.track-hero h1 {
  margin: 16px 0 10px;
  font-size: clamp(34px, 4vw, 48px);
  letter-spacing: -0.03em;
}
.track-hero p {
  margin: 0 auto 28px;
  color: rgba(255, 255, 255, 0.75);
}
.search-box {
  display: flex;
  gap: 12px;
  padding: 10px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.97);
  box-shadow: 0 26px 60px -20px rgba(0, 0, 0, 0.45);
}
.track-input :deep(.el-input__wrapper) {
  box-shadow: none !important;
  border-radius: 14px;
  padding: 0 16px;
}
.track-input :deep(.el-input__inner) {
  font-size: 18px;
  height: 52px;
  color: #142a33;
}
.search-btn {
  height: 54px;
  padding: 0 34px;
  font-size: 16px;
  border-radius: 14px;
  flex-shrink: 0;
}
.sample-row {
  margin-top: 18px;
  display: flex;
  justify-content: center;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.68);
}
.sample-chip {
  border: 1px solid rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.09);
  color: #fff;
  padding: 4px 11px;
  border-radius: 99px;
  font-size: 12px;
  cursor: pointer;
}
.sample-chip:hover {
  background: rgba(255, 255, 255, 0.2);
}
.track-body {
  margin-top: -32px;
  position: relative;
  z-index: 3;
}
.shipment-result {
  padding: 26px 28px;
}
.result-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--line);
}
.tracking-title {
  font-size: 23px;
  letter-spacing: 0.02em;
}
.signed-stamp {
  padding: 8px 14px;
  border: 2px solid rgba(45, 138, 110, 0.55);
  border-radius: 12px;
  color: #23785b;
  font-weight: 800;
  text-align: center;
  line-height: 1.3;
  transform: rotate(-4deg);
}
.signed-stamp small {
  font-size: 10px;
  font-weight: 600;
}
.guide-grid {
  margin-top: 10px;
}
.guide-num {
  font-size: 26px;
  font-weight: 900;
  color: rgba(23, 107, 99, 0.35);
}
.guide-card h4 {
  margin: 8px 0 6px;
  font-size: 17px;
}
.guide-card p {
  margin: 0;
  font-size: 13px;
  color: #687b82;
  line-height: 1.7;
}
.m-0 { margin: 0; }
.mt-8 { margin-top: 8px; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
@media (max-width: 640px) {
  .search-box {
    flex-direction: column;
  }
  .search-btn { width: 100%; }
  .result-head { flex-direction: column; align-items: flex-start; }
}
</style>
