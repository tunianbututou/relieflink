<template>
  <div>
    <div class="page-head">
      <div>
        <h2>我的成就与荣誉证书</h2>
        <p>每一份善意都值得被铭记。签收履约后自动累计积分与专属证书，支持下载 PDF 与公开防伪查验。</p>
      </div>
      <el-button round :icon="Refresh" :loading="loading" @click="loadData">刷新成就</el-button>
    </div>

    <div v-loading="loading" class="level-hero mb-24">
      <div class="level-main">
        <div class="level-badge-icon"><el-icon :size="38"><Trophy /></el-icon></div>
        <div>
          <div class="level-eyebrow">{{ authState.user?.name }} · 公益信用档案</div>
          <h2>Lv.{{ data.level || 1 }} · {{ data.level_name || '爱心启程者' }}</h2>
          <div class="level-progress-row">
            <el-progress :percentage="levelProgress" :stroke-width="10" color="#ffb07c" :show-text="false" style="width: 280px; max-width: 100%" />
            <span class="level-next-text">{{ levelHint }}</span>
          </div>
        </div>
      </div>
      <div class="level-metrics">
        <div class="l-metric"><span>公益积分</span><strong class="num">{{ fmtNum(data.points) }}</strong></div>
        <div class="l-metric"><span>志愿工时</span><strong class="num">{{ fmtNum(data.volunteer_hours) }}<small> h</small></strong></div>
        <div class="l-metric"><span>信用分</span><strong class="num">{{ data.credit_score ?? 100 }}</strong></div>
        <div class="l-metric"><span>已获得证书</span><strong class="num">{{ certificates.length }}<small> 张</small></strong></div>
      </div>
    </div>

    <div class="panel mb-24">
      <div class="flex-between flex-wrap gap-12 mb-16">
        <div>
          <h3 class="m-0">荣誉徽章墙（{{ earnedBadges }}/{{ badges.length || defaultBadges.length }}）</h3>
          <p class="text-muted fs-13 m-0 mt-4">徽章在达成对应公益里程碑后自动点亮</p>
        </div>
        <span class="pill pill-green">持续行动 · 点亮更多</span>
      </div>
      <div class="badge-grid">
        <div v-for="b in displayBadges" :key="b.code || b.name" class="badge-card" :class="{ earned: b.earned }">
          <div class="badge-icon-wrap">
            <span v-if="b.icon && isEmoji(b.icon)" class="badge-emoji">{{ b.icon }}</span>
            <el-icon v-else :size="30"><Medal v-if="b.earned" /><Lock v-else /></el-icon>
          </div>
          <strong>{{ b.name }}</strong>
          <p>{{ b.description || categoryText(b.category) }}</p>
          <div class="badge-foot">
            <el-tag v-if="b.earned" type="success" size="small" effect="plain" round>已点亮</el-tag>
            <el-tag v-else type="info" size="small" effect="plain" round>未获得</el-tag>
            <small v-if="b.earned && b.earned_at" class="text-muted">{{ fmtTime(b.earned_at, false) }}</small>
          </div>
        </div>
      </div>
    </div>

    <div class="panel mb-24">
      <div class="flex-between flex-wrap gap-12 mb-16">
        <div>
          <h3 class="m-0">我的公益荣誉证书</h3>
          <p class="text-muted fs-13 m-0 mt-4">每张证书均带唯一编号与查验码，支持社会公开查验</p>
        </div>
        <el-button type="primary" plain round @click="router.push('/achievements')">前往公开证书查验页</el-button>
      </div>

      <div v-if="certificates.length" class="cert-grid">
        <div v-for="c in certificates" :key="c.id || c.cert_no" class="cert-card-item">
          <div class="cert-ribbon">荣誉证书</div>
          <h4>{{ c.title || '公益捐赠荣誉证书' }}</h4>
          <p class="cert-demand">{{ c.demand_title || '救灾物资驰援专项' }}</p>
          <p class="cert-summary">{{ c.summary || '所捐物资已完成签收并纳入公开履约记录' }}</p>
          <div class="cert-info-row">
            <span class="num">{{ c.cert_no }}</span>
            <span>{{ fmtTime(c.issued_at, false) }}</span>
          </div>
          <div class="cert-actions">
            <el-button size="small" round @click="preview(c)">预览证书</el-button>
            <el-button size="small" class="btn-orange" type="primary" round @click="download(c)">下载 PDF</el-button>
            <el-button size="small" link type="success" @click="goVerify(c)">去公开查验 →</el-button>
          </div>
        </div>
      </div>
      <el-empty v-else description="暂未获得证书：捐赠物资完成签收，或志愿服务完成工时确认后，将自动颁发证书" :image-size="90" />
    </div>

    <div class="panel">
      <h3 class="m-0 mb-12">积分与证书获取规则（公开透明）</h3>
      <div class="grid-2 rule-grid">
        <div class="rule-item"><span class="rule-dot info"></span><div><strong>单纯认领意向不计积分</strong><p>提交认领仅代表捐助意愿，未发货或超时释放均不会转化为积分或证书，防止刷榜与虚增履约。</p></div></div>
        <div class="rule-item"><span class="rule-dot primary"></span><div><strong>填单发运记录小额信用行为</strong><p>在时限内填写真实运单并发运，形成信用履约记录；实物完成签收后才正式计入积分与荣誉。</p></div></div>
        <div class="rule-item"><span class="rule-dot success"></span><div><strong>签收后计积分并颁发证书</strong><p>物资经需求方或仓库责任人确认签收/入库后，按实际签收量与履约及时性核算积分并自动签发证书。</p></div></div>
        <div class="rule-item"><span class="rule-dot warning"></span><div><strong>志愿工时经确认后累计</strong><p>志愿服务时长需由需求方或管理员确认后入账，线下官方志愿服务证明经平台核验后展示在档案中。</p></div></div>
      </div>
    </div>

    <el-dialog v-model="previewVisible" title="证书预览" width="820px">
      <div v-if="currentCert" class="cert-paper">
        <div class="flex-between mb-12">
          <span class="pill pill-green">驰援云桥公益存证</span>
          <span class="text-muted fs-12 num">{{ currentCert.cert_no }}</span>
        </div>
        <div class="flex-between flex-wrap gap-16 mb-12">
          <div>
            <div class="text-green fs-13">驰援云桥 · 救灾物资协同与透明履约平台</div>
            <h2 class="cert-title">{{ currentCert.title || '公益捐赠荣誉证书' }}</h2>
          </div>
          <div class="cert-seal">驰援云桥<br />公益存证</div>
        </div>
        <div class="cert-to">致 {{ authState.user?.name || '爱心人士' }}</div>
        <p class="text-muted">感谢您以实际行动回应社会急需，每一份善意都经由运单与签收真实抵达。</p>
        <div class="cert-box">
          <strong>{{ currentCert.demand_title || '救灾物资驰援专项' }}</strong>
          <p class="m-0 mt-8 fs-13 text-muted">{{ currentCert.summary || '所捐物资已完成签收并纳入公开履约记录' }}</p>
        </div>
        <div class="flex-between flex-wrap gap-12 mt-16 fs-12 text-muted num">
          <span>查验码：{{ currentCert.verify_code || '—' }}</span>
          <span>签发日期：{{ fmtTime(currentCert.issued_at, false) }}</span>
        </div>
      </div>
      <template #footer>
        <el-button @click="goVerify(currentCert)">去公开查验</el-button>
        <el-button type="primary" class="btn-orange" @click="download(currentCert)">下载 PDF 证书</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Trophy, Medal, Lock } from '@element-plus/icons-vue'
import { http } from '../../api'
import { authState } from '../../auth'
import { downloadCertificatePdf } from '../../utils/certificatePdf'
import { fmtNum, fmtTime } from '../../utils/format'

const router = useRouter()
const loading = ref(false)
const data = ref<any>({})
const previewVisible = ref(false)
const currentCert = ref<any>(null)

const certificates = computed(() => data.value.certificates || [])
const badges = computed(() => data.value.badges || [])
const defaultBadges = [
  { code: 'first', name: '首次驰援', icon: '🕊️', description: '完成首笔签收履约捐赠', earned: false },
  { code: 'reliable', name: '信守承诺', icon: '🤝', description: '在承诺时限内完成发货签收', earned: false },
  { code: 'volunteer', name: '一线同行', icon: '🦺', description: '累计确认志愿服务工时达标', earned: false },
  { code: 'guardian', name: '透明守护', icon: '🛡️', description: '积极参与物资信息核验与反馈', earned: false },
]
const displayBadges = computed(() => (badges.value.length ? badges.value : defaultBadges))
const earnedBadges = computed(() => badges.value.filter((b: any) => b.earned).length)

const nextLevelPoints = computed(() => {
  if (data.value.next_level_points) return Number(data.value.next_level_points)
  if (data.value.level_max_points) return Number(data.value.level_max_points)
  return (Number(data.value.level || 1) + 1) * 200
})
const prevLevelPoints = computed(() => Number(data.value.prev_level_points || data.value.level_min_points || (Number(data.value.level || 1) - 1) * 200))
const levelProgress = computed(() => {
  const span = Math.max(1, nextLevelPoints.value - prevLevelPoints.value)
  const cur = Number(data.value.points || 0) - prevLevelPoints.value
  return Math.min(100, Math.max(4, Math.round((cur / span) * 100)))
})
const levelHint = computed(() => {
  if (nextLevelPoints.value <= Number(data.value.points || 0)) return '已达当前最高荣誉阶梯'
  return `距离下一等级还需 ${nextLevelPoints.value - Number(data.value.points || 0)} 积分`
})

function isEmoji(str: string) {
  return !/^[a-zA-Z0-9_-]+$/.test(str)
}

function categoryText(cat: string) {
  const map: Record<string, string> = { DONATION: '捐赠履约类徽章', VOLUNTEER: '志愿协作类徽章', CREDIT: '信用守约类徽章' }
  return map[cat] || '公益里程碑徽章'
}

function preview(c: any) {
  currentCert.value = c
  previewVisible.value = true
}

function download(c: any) {
  if (!c) return
  downloadCertificatePdf(c, authState.user?.name || '爱心人士')
  ElMessage.success('证书 PDF 已开始下载')
}

function goVerify(c: any) {
  if (!c?.cert_no) return
  router.push({ path: '/achievements', query: { cert_no: c.cert_no } })
}

async function loadData() {
  loading.value = true
  try {
    const res = await http.get('/achievements/me')
    data.value = res.data || {}
  } catch {
    data.value = {}
  } finally {
    loading.value = false
  }
}

onMounted(loadData)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.level-hero { border-radius: 24px; padding: 28px 32px; background: radial-gradient(circle at 92% 10%, rgba(233, 120, 61, 0.28), transparent 36%), linear-gradient(135deg, #123c3a, #142a33); color: #fff; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 28px; box-shadow: 0 18px 40px -20px rgba(20, 42, 51, 0.55); }
.level-main { display: flex; align-items: center; gap: 20px; }
.level-badge-icon { width: 76px; height: 76px; border-radius: 22px; background: linear-gradient(140deg, rgba(255, 176, 124, 0.25), rgba(233, 120, 61, 0.12)); border: 1px solid rgba(255, 176, 124, 0.35); color: #ffb07c; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.level-eyebrow { font-size: 13px; color: rgba(255, 255, 255, 0.65); margin-bottom: 6px; }
.level-main h2 { margin: 0 0 14px; font-size: 28px; color: #fff; }
.level-progress-row { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.level-next-text { font-size: 12px; color: rgba(255, 255, 255, 0.72); }
.level-metrics { display: grid; grid-template-columns: repeat(4, auto); gap: 26px; }
.l-metric { display: flex; flex-direction: column; gap: 6px; }
.l-metric span { font-size: 12px; color: rgba(255, 255, 255, 0.62); }
.l-metric strong { font-size: 26px; color: #fff; }
.l-metric small { font-size: 13px; font-weight: 500; }
.badge-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }
.badge-card { padding: 20px 18px; border-radius: 18px; background: #f6f8f8; border: 1px solid rgba(20, 42, 51, 0.06); filter: grayscale(1); opacity: 0.7; display: flex; flex-direction: column; align-items: center; text-align: center; transition: all 0.2s; }
.badge-card.earned { background: linear-gradient(160deg, #fffaf3, #f1faf7); border-color: rgba(23, 107, 99, 0.18); filter: none; opacity: 1; box-shadow: 0 10px 24px -16px rgba(23, 107, 99, 0.28); }
.badge-icon-wrap { width: 62px; height: 62px; border-radius: 50%; background: #fff; display: flex; align-items: center; justify-content: center; margin-bottom: 12px; color: #a8b5b9; box-shadow: 0 6px 16px -8px rgba(20, 42, 51, 0.18); }
.badge-card.earned .badge-icon-wrap { color: #e9783d; }
.badge-emoji { font-size: 32px; line-height: 1; }
.badge-card strong { font-size: 15px; color: #142a33; }
.badge-card p { font-size: 12px; color: #687b82; margin: 8px 0 12px; line-height: 1.5; min-height: 36px; }
.badge-foot { display: flex; flex-direction: column; align-items: center; gap: 6px; }
.badge-foot small { font-size: 11px; }
.cert-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.cert-card-item { position: relative; overflow: hidden; padding: 24px; border-radius: 20px; background: linear-gradient(145deg, #fffdf8, #f6f3ea); border: 1px solid rgba(176, 139, 74, 0.3); box-shadow: 0 10px 28px -18px rgba(142, 106, 45, 0.25); }
.cert-ribbon { display: inline-block; padding: 4px 12px; border-radius: 999px; background: rgba(23, 107, 99, 0.1); color: #176b63; font-size: 12px; font-weight: 700; margin-bottom: 12px; }
.cert-card-item h4 { margin: 0 0 8px; font-size: 20px; font-family: 'Songti SC', 'STSong', serif; color: #142a33; }
.cert-demand { margin: 0 0 6px; font-size: 14px; font-weight: 600; color: #8f5a2b; }
.cert-summary { margin: 0 0 14px; font-size: 13px; color: #5d7078; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.cert-info-row { display: flex; justify-content: space-between; font-size: 12px; color: #7a8b91; margin-bottom: 14px; padding-top: 12px; border-top: 1px dashed rgba(176, 139, 74, 0.3); }
.cert-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cert-title { margin: 6px 0 0; font-size: 32px; font-family: 'Songti SC', 'STSong', serif; color: #142a33; }
.cert-to { font-size: 22px; font-weight: 700; color: #176b63; margin: 16px 0 8px; }
.cert-box { background: #fff6ea; border-radius: 14px; padding: 14px 18px; margin-top: 12px; color: #8f5a2b; }
.rule-grid { row-gap: 16px; }
.rule-item { display: flex; gap: 12px; align-items: flex-start; padding: 14px 16px; background: #f8fafa; border-radius: 14px; }
.rule-item strong { font-size: 14px; color: #142a33; }
.rule-item p { margin: 6px 0 0; font-size: 13px; color: #687b82; line-height: 1.6; }
.rule-dot { width: 10px; height: 10px; border-radius: 50%; margin-top: 5px; flex-shrink: 0; }
.rule-dot.info { background: #8aa1a8; }
.rule-dot.primary { background: #3a6ea5; }
.rule-dot.success { background: #176b63; }
.rule-dot.warning { background: #e9783d; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.m-0 { margin: 0; }
.mt-4 { margin-top: 4px; }
.mt-8 { margin-top: 8px; }
.mt-16 { margin-top: 16px; }
.mb-12 { margin-bottom: 12px; }
.mb-16 { margin-bottom: 16px; }
.mb-24 { margin-bottom: 24px; }
@media (max-width: 1100px) {
  .badge-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .level-metrics { grid-template-columns: repeat(2, 1fr); gap: 16px 30px; }
}
@media (max-width: 760px) {
  .badge-grid, .cert-grid { grid-template-columns: 1fr; }
}
</style>
