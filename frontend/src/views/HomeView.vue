<template>
  <div class="home-page">
    <PublicHeader />

    <section class="hero-section">
      <div class="hero-glow glow-a"></div>
      <div class="hero-glow glow-b"></div>
      <svg class="bridge-art" viewBox="0 0 1200 420" preserveAspectRatio="none" aria-hidden="true">
        <path d="M-80 360 Q 560 20 1280 330" stroke="rgba(255,255,255,0.10)" stroke-width="2" fill="none" />
        <path d="M-80 380 Q 560 55 1280 355" stroke="rgba(233,120,61,0.22)" stroke-width="2" fill="none" />
        <path d="M80 318v-82M200 280v-86M320 248v-86M440 228v-80M560 216v-72M680 216v-72M800 228v-80M920 250v-86M1040 282v-86" stroke="rgba(255,255,255,0.07)" stroke-width="1.5" />
      </svg>

      <div class="page-container hero-inner">
        <div class="hero-copy">
          <div class="hero-badge"><span class="pulse-dot"></span>驰援云桥 · 救灾物资协同与透明履约平台</div>
          <h1>让每一份救灾善意<br />穿过认领，<em>真实抵达</em></h1>
          <p class="hero-lead">连接一线真实需求、捐赠认领、物流运单与仓库签收。认领只是起点，签收才是进度——每一笔善意都有据可查。</p>
          <div class="principle-tags">
            <span><el-icon><CircleCheckFilled /></el-icon>工具免费</span>
            <span><el-icon><Lock /></el-icon>权责清晰</span>
            <span><el-icon><DataLine /></el-icon>数据可溯</span>
          </div>
          <div class="hero-cta">
            <el-button type="primary" size="large" class="btn-orange hero-btn" @click="router.push('/demands')">
              立即挑需求<el-icon class="ml-6"><ArrowRight /></el-icon>
            </el-button>
            <el-button size="large" class="hero-glass-btn" @click="router.push('/track')">
              <el-icon class="mr-6"><Van /></el-icon>查物流轨迹
            </el-button>
          </div>
          <p class="hero-boundary">免费信息化协同工具 · 不收取佣金 · 平台不包办线下救援执行</p>
        </div>

        <div class="hero-ledger">
          <div class="ledger-head">
            <div>
              <span class="live-tag"><i></i> LIVE</span>
              <strong>公开履约实时账本</strong>
            </div>
            <el-icon color="rgba(255,255,255,0.65)"><View /></el-icon>
          </div>
          <div class="ledger-grid">
            <div>
              <span>已签收实物</span>
              <strong class="num">{{ fmtNum(cards.received_qty) }}</strong>
              <small>计入实物到位</small>
            </div>
            <div>
              <span>当前运输在途</span>
              <strong class="num">{{ fmtNum(cards.in_transit_qty) }}</strong>
              <small>有运单 ≠ 已签收</small>
            </div>
          </div>
          <div class="ledger-bars">
            <div class="ledger-bar-row">
              <div class="progress-row"><span>实物签收到位率</span><strong>{{ fmtRate(cards.fulfillment_rate) }}</strong></div>
              <div class="ledger-track"><span class="green" :style="{ width: rateBar(cards.fulfillment_rate) + '%' }"></span></div>
            </div>
            <div class="ledger-bar-row">
              <div class="progress-row"><span>发运与在途覆盖（参考）</span><strong>{{ fmtRate(ledgerCoverage) }}</strong></div>
              <div class="ledger-track"><span class="orange" :style="{ width: rateBar(ledgerCoverage) + '%' }"></span></div>
            </div>
          </div>
          <div class="ledger-funnel">
            <div><b>{{ cards.active_claim_people ?? 0 }}</b><span>当前认领人数</span></div>
            <el-icon><ArrowRight /></el-icon>
            <div><b>{{ cards.waybill_people ?? 0 }}</b><span>已填运单</span></div>
            <el-icon><ArrowRight /></el-icon>
            <div><b>{{ overview.funnel?.received_people ?? 0 }}</b><span>已到货签收</span></div>
          </div>
          <div class="ledger-note">超时未填单已自动释放 {{ cards.expired_claims || overview.funnel?.expired_count || 0 }} 笔意向，不占用虚假库存。</div>
        </div>
      </div>
    </section>

    <div class="page-container metrics-wrap">
      <div class="metrics-ribbon">
        <div class="metric-item">
          <span class="metric-icon green"><FirstAidKit /></span>
          <div><small>履约中物资需求</small><strong class="num">{{ cards.active_demands ?? 0 }}<em>项</em></strong></div>
        </div>
        <div class="metric-item">
          <span class="metric-icon blue"><Van /></span>
          <div><small>当前在途物资</small><strong class="num">{{ fmtNum(cards.in_transit_qty) }}<em>件/单位</em></strong></div>
        </div>
        <div class="metric-item">
          <span class="metric-icon orange"><CircleCheckFilled /></span>
          <div><small>累计到货签收</small><strong class="num">{{ fmtNum(cards.received_qty) }}<em>件/单位</em></strong></div>
        </div>
        <div class="metric-item">
          <span class="metric-icon purple"><Avatar /></span>
          <div><small>活跃志愿协作</small><strong class="num">{{ cards.volunteers_active ?? 0 }}<em>人</em></strong></div>
        </div>
      </div>
    </div>

    <section v-if="events.length" class="page-container event-section">
      <div class="section-head">
        <div>
          <div class="section-eyebrow">Ongoing Relief Events</div>
          <h2 class="section-title">正在响应的救援行动</h2>
          <p class="section-subtitle">点击事件卡片可进入对应事件的需求专场</p>
        </div>
      </div>
      <div class="event-grid">
        <div v-for="ev in events.slice(0, 3)" :key="ev.id" class="event-card" @click="router.push({ path: '/demands', query: { event_id: ev.id } })">
          <div class="event-cover">
            <img v-if="ev.image" :src="ev.image" :alt="ev.title" />
            <div class="event-cover-shade"></div>
            <div class="event-badges">
              <span v-if="ev.official" class="official-badge"><el-icon><CircleCheckFilled /></el-icon>官方核验</span>
              <span class="level-badge">{{ ev.level || '应急响应' }}</span>
            </div>
            <div class="event-title-wrap">
              <div class="event-region">{{ ev.region }} · {{ ev.type || '自然灾害' }}</div>
              <h3>{{ ev.title }}</h3>
            </div>
          </div>
          <div class="event-foot">
            <div><b>{{ ev.demand_count ?? 0 }}</b> 项需求</div>
            <div><b>{{ ev.demand_org_count ?? 0 }}</b> 家机构</div>
            <div>签收率 <b class="text-green">{{ fmtRate(ev.received_rate) }}</b></div>
            <el-icon class="event-arrow"><ArrowRight /></el-icon>
          </div>
        </div>
      </div>
    </section>

    <section class="page-section ranking-section">
      <div class="page-container">
        <div class="section-head">
          <div>
            <div class="section-eyebrow">Public Rankings</div>
            <h2 class="section-title">救援热榜与日期榜</h2>
            <p class="section-subtitle">热度代表社会关注与协同活跃度，履约率与签收实物始终独立呈现</p>
          </div>
          <div class="view-switch">
            <el-radio-group v-model="rankView" size="small">
              <el-radio-button value="list">榜单视图</el-radio-button>
              <el-radio-button value="chart">图表视图</el-radio-button>
            </el-radio-group>
          </div>
        </div>

        <div class="grid-2">
          <div class="panel rank-panel">
            <div class="rank-panel-head">
              <div class="rank-heading"><span class="rank-flame">🔥</span><div><strong>实时救援热榜</strong><small>社会关注与协同热度综合排行</small></div></div>
              <div class="flex-center gap-8">
                <el-button link type="primary" size="small" @click="router.push('/transparency?scope=event')">按事件看公示</el-button>
                <el-tag size="small" type="danger" effect="plain" round>实时更新</el-tag>
              </div>
            </div>
            <div class="metric-tabs">
              <button v-for="m in metricOptions" :key="m.value" :class="{ active: hotMetric === m.value }" @click="hotMetric = m.value">{{ m.label }}</button>
            </div>
            <div v-if="rankView === 'list'" class="rank-list">
              <div v-for="item in hotRanking" :key="item.id" class="rank-row" @click="router.push({ path: '/demands', query: { event_id: item.id } })">
                <span class="rank-no" :class="`top-${item.rank}`">{{ item.rank }}</span>
                <div class="rank-info">
                  <strong>{{ item.title }}</strong>
                  <span>{{ item.subtitle }}</span>
                  <div class="rank-bar"><i :style="{ width: barWidth(item.value, hotRanking) + '%' }"></i></div>
                </div>
                <div class="rank-value"><b class="num">{{ item.value }}</b><small>{{ item.unit }}</small><span v-if="item.delta" class="delta">{{ item.delta }}</span></div>
              </div>
              <el-empty v-if="!hotRanking.length" description="暂无热榜数据" :image-size="70" />
            </div>
            <EChart v-else :option="rankChartOption(hotRanking)" height="360" />
          </div>

          <div class="panel rank-panel">
            <div class="rank-panel-head">
              <div class="rank-heading"><span class="rank-flame date">📅</span><div><strong>日期履约榜</strong><small>按指定时间窗口观察救援响应</small></div></div>
              <el-tag size="small" type="success" effect="plain" round>可溯时间窗</el-tag>
            </div>
            <div class="date-filter-row">
              <el-date-picker v-model="dateRange" type="daterange" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" value-format="YYYY-MM-DD" size="small" class="date-range" />
              <el-select v-model="dateMetric" size="small" style="width: 118px">
                <el-option v-for="m in metricOptions" :key="m.value" :label="m.label" :value="m.value" />
              </el-select>
            </div>
            <div v-if="rankView === 'list'" class="rank-list">
              <div v-for="item in dateRanking" :key="item.id" class="rank-row" @click="router.push({ path: '/demands', query: { event_id: item.id } })">
                <span class="rank-no" :class="`top-${item.rank}`">{{ item.rank }}</span>
                <div class="rank-info">
                  <strong>{{ item.title }}</strong>
                  <span>{{ item.subtitle }}</span>
                  <div class="rank-bar green"><i :style="{ width: barWidth(item.value, dateRanking) + '%' }"></i></div>
                </div>
                <div class="rank-value"><b class="num">{{ item.value }}</b><small>{{ item.unit }}</small><span v-if="item.trend" class="trend-text">{{ trendLabel(item.trend) }}</span></div>
              </div>
              <el-empty v-if="!dateRanking.length" description="该时间段暂无榜单数据" :image-size="70" />
            </div>
            <EChart v-else :option="rankChartOption(dateRanking)" height="360" />
          </div>
        </div>
      </div>
    </section>

    <section class="page-section urgent-section">
      <div class="page-container">
        <div class="section-head">
          <div>
            <div class="section-eyebrow">Urgent Needs</div>
            <h2 class="section-title">急需物资，等一次真实发运</h2>
            <p class="section-subtitle">实物到位只统计签收数量；待发货认领仅为意向占用，超时自动释放</p>
          </div>
          <div class="flex-center gap-12 flex-wrap">
            <el-radio-group v-model="urgentFilter" size="small">
              <el-radio-button value="all">全部急需</el-radio-button>
              <el-radio-button value="urgent">紧急优先</el-radio-button>
              <el-radio-button value="saturation">可饱和增援</el-radio-button>
            </el-radio-group>
            <el-button link type="primary" @click="router.push('/demands')">查看全部需求<el-icon><ArrowRight /></el-icon></el-button>
          </div>
        </div>

        <div v-loading="demandLoading" class="demands-grid">
          <DemandCard v-for="item in filteredUrgent" :key="item.id" :demand="item" @changed="fetchDemands" />
        </div>
        <el-empty v-if="!demandLoading && !filteredUrgent.length" description="当前筛选条件下暂无募集中的需求，可前往需求大厅查看全部状态">
          <el-button type="primary" @click="router.push('/demands')">进入需求大厅</el-button>
        </el-empty>
      </div>
    </section>

    <section class="mechanism-section">
      <div class="page-container">
        <div class="mechanism-layout">
          <div>
            <div class="section-eyebrow">Mechanism</div>
            <h2 class="section-title">为什么“认领”不等于“已捐”？</h2>
            <p class="mech-intro">善意需要被记录，更需要被履约规则温柔而坚定地约束。平台用四道关口防止“数字超募”与虚假繁荣。</p>
            <div class="mech-steps">
              <div v-for="step in mechanismSteps" :key="step.no" class="mech-step">
                <span class="mech-no">{{ step.no }}</span>
                <div>
                  <h4>{{ step.title }}</h4>
                  <p>{{ step.desc }}</p>
                </div>
              </div>
            </div>
            <div class="notice-strip warning mt-20">
              <el-icon color="#e9783d" size="20" class="shrink-0"><WarningFilled /></el-icon>
              <div><strong>饱和救援机制：</strong>当发运覆盖率达到 100% 后仍欢迎愿意驰援的捐赠人提交“饱和增援”，由需求方统筹调配或联系改配到其他紧缺点位，平台不做粗暴拒捐。</div>
            </div>
          </div>
          <div class="panel funnel-visual-card">
            <div class="flex-between mb-12">
              <strong>全平台认领转化漏斗（人数）</strong>
              <span class="pill pill-green">实时统计</span>
            </div>
            <EChart :option="funnelChartOption" height="270" />
            <div class="funnel-legend-note">
              <span><i style="background:#4d8ea8"></i>认领人数 ≠ 已捐人数</span>
              <span><i style="background:#e9783d"></i>已填运单 ≠ 已签收</span>
              <span><i style="background:#176b63"></i>签收才计入实物到位</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="page-section">
      <div class="page-container portal-entry-grid">
        <div class="portal-card volunteer-card">
          <div class="portal-icon"><el-icon :size="26"><Avatar /></el-icon></div>
          <div class="section-eyebrow">Volunteer Collaboration</div>
          <h3>志愿服务，有边界才更专业</h3>
          <p>核验线下官方授权，按“岗位包”授予明确有效期与白名单权限。支持代报需求草稿、协助到货清点，但永不接管初审、批复与库存过账。</p>
          <div class="tag-row"><span>岗位包授权</span><span>双级审批</span><span>工时留痕</span></div>
          <div class="portal-actions">
            <el-button type="primary" round @click="enterVolunteer">体验志愿者视角</el-button>
            <el-button round @click="router.push('/app/volunteers')">查看志愿协作</el-button>
          </div>
        </div>
        <div class="portal-card transparency-card">
          <div class="portal-icon orange"><el-icon :size="26"><DataAnalysis /></el-icon></div>
          <div class="section-eyebrow">Radical Transparency</div>
          <h3>每一笔物资去向，都经得起追问</h3>
          <p>严格区分累计收到、当前库存、在途物资与送达发放。公开趋势、漏斗、费用承担与异常预警，支持 PDF / Excel / CSV 一键导出。</p>
          <div class="tag-row"><span>全链路指标</span><span>按行动/分类查看</span><span>侧重可切换</span><span>一键导出</span></div>
          <div class="portal-actions flex-wrap">
            <el-button type="primary" round @click="router.push('/transparency')">全平台公示</el-button>
            <el-button round @click="router.push('/transparency?scope=event')">按事件行动</el-button>
            <el-button round @click="router.push('/transparency?scope=category')">按物资专项</el-button>
            <el-button round @click="router.push('/transparency?scope=focus&focus=urgent_gap')">紧急缺口专题</el-button>
          </div>
        </div>
      </div>
    </section>

    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { http, toastError } from '../api'
import { fmtNum, fmtRate, rateBar } from '../utils/format'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import DemandCard from '../components/DemandCard.vue'
import EChart from '../components/EChart.vue'

const router = useRouter()
const overview = ref<any>({})
const events = ref<any[]>([])
const hotList = ref<any[]>([])
const dateList = ref<any[]>([])
const demands = ref<any[]>([])
const demandLoading = ref(false)
const hotMetric = ref('comprehensive')
const dateMetric = ref('fulfillment')
const dateRange = ref<[string, string] | null>(null)
const rankView = ref('list')
const urgentFilter = ref('all')

const metricOptions = [
  { label: '综合热度', value: 'comprehensive' },
  { label: '紧急程度', value: 'urgent' },
  { label: '增长最快', value: 'growth' },
  { label: '履约效率', value: 'fulfillment' },
]

const mechanismSteps = [
  { no: '01', title: '提交认领意向 · 不计实物进度', desc: '“我要捐”只锁定意向记录，页面同时展示认领人数、待发货人数与发运覆盖，绝不把认领量画成已筹进度。' },
  { no: '02', title: '限时填写运单 · 超时自动释放', desc: '默认 24 小时内填写有效运单号，支持一次合理延期与主动取消。超时未填自动释放，且不记为已捐。' },
  { no: '03', title: '物流节点跟踪 · 在途独立成线', desc: '运单关联承运商与轨迹节点，在途覆盖率用独立细线呈现，与已签收实物进度条严格分开。' },
  { no: '04', title: '到货责任签收 · 到账才发证书', desc: '仓库责任人或需求现场完成签收后，累计收到、库存与分发链条才同步更新，并触发捐赠荣誉证书。' },
]

const cards = computed(() => overview.value.cards || {})
const hotRanking = computed(() => hotList.value || [])
const dateRanking = computed(() => dateList.value || [])
const ledgerCoverage = computed(() => {
  const req = Number(cards.value.required_qty || 0)
  if (!req) return 0
  return (Number(cards.value.in_transit_qty || 0) / req) * 100
})

const filteredUrgent = computed(() => {
  let list = [...demands.value]
  if (urgentFilter.value === 'urgent') {
    list = list.filter((d) => ['URGENT', 'CRITICAL', 'SEVERE', 'HIGH', '紧急', '特急'].includes(d.urgency))
  } else if (urgentFilter.value === 'saturation') {
    list = list.filter((d) => Number(d.stats?.shipment_coverage_rate || 0) < 120)
  }
  return list.slice(0, 6)
})

const funnelChartOption = computed(() => {
  const f = overview.value.funnel || {}
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 人' },
    series: [
      {
        type: 'funnel',
        left: '8%',
        right: '8%',
        top: 12,
        bottom: 8,
        width: '84%',
        minSize: '32%',
        maxSize: '100%',
        sort: 'none',
        gap: 6,
        label: { show: true, position: 'inside', formatter: '{b}\n{c} 人', color: '#fff', fontWeight: 700 },
        itemStyle: { borderRadius: 8 },
        data: [
          { value: f.total_claim_people ?? 0, name: '累计认领意向', itemStyle: { color: '#4d8ea8' } },
          { value: f.unshipped_people ?? 0, name: '待发货占用（参考）', itemStyle: { color: '#d99a2b' } },
          { value: f.waybill_people ?? 0, name: '已填运单 / 在途', itemStyle: { color: '#e9783d' } },
          { value: f.received_people ?? 0, name: '已到货签收', itemStyle: { color: '#176b63' } },
        ],
      },
    ],
  }
})

function barWidth(value: any, list: any[]) {
  const max = Math.max(...list.map((i) => Number(i.value || 0)), 1)
  return Math.max(6, (Number(value || 0) / max) * 100)
}

function rankChartOption(list: any[]) {
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 12, right: 24, top: 20, bottom: 12, containLabel: true },
    xAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f3' } } },
    yAxis: { type: 'category', inverse: true, data: list.map((i) => i.title).map((t) => String(t).slice(0, 10)), axisLine: { show: false }, axisTick: { show: false } },
    series: [{ type: 'bar', data: list.map((i) => i.value), barWidth: 18, itemStyle: { borderRadius: [0, 8, 8, 0] }, label: { show: true, position: 'right', color: '#4c626a' } }],
  }
}

function trendLabel(trend: any) {
  if (typeof trend === 'string') return trend
  return trend > 0 ? `↑ ${trend}` : ''
}

async function fetchRankings() {
  try {
    const res = await http.get('/rankings', { params: { type: 'hot', metric: hotMetric.value } })
    hotList.value = res.data?.items || []
  } catch {
    hotList.value = []
  }
  try {
    const params: any = { type: 'date', metric: dateMetric.value }
    if (dateRange.value?.[0]) params.date_from = dateRange.value[0]
    if (dateRange.value?.[1]) params.date_to = dateRange.value[1]
    const res = await http.get('/rankings', { params })
    dateList.value = res.data?.items || []
  } catch {
    dateList.value = []
  }
}

async function fetchDemands() {
  demandLoading.value = true
  try {
    const res = await http.get('/demands', { params: { status: 'PUBLISHED', sort: 'urgent' } })
    demands.value = Array.isArray(res.data) ? res.data : []
  } catch {
    demands.value = []
  } finally {
    demandLoading.value = false
  }
}

async function enterVolunteer() {
  try {
    const res = await http.post('/auth/demo', { role: 'volunteer' })
    const { setAuth } = await import('../auth')
    setAuth(res.data.token, res.data.user)
    router.push('/app/volunteers')
  } catch (err) {
    toastError(err, '志愿者演示登录失败')
  }
}

watch([hotMetric, dateMetric, dateRange], fetchRankings)

onMounted(async () => {
  fetchRankings()
  fetchDemands()
  const [ov, ev] = await Promise.allSettled([http.get('/stats/overview'), http.get('/events')])
  if (ov.status === 'fulfilled') overview.value = ov.value.data || {}
  if (ev.status === 'fulfilled') {
    const list = Array.isArray(ev.value.data) ? ev.value.data : []
    events.value = [...list].sort((a, b) => Number(b.heat_score || 0) - Number(a.heat_score || 0))
  }
})
</script>

<style scoped>
.home-page {
  background: var(--bg);
}
.hero-section {
  position: relative;
  overflow: hidden;
  background:
    radial-gradient(circle at 80% 15%, rgba(33, 135, 124, 0.36), transparent 38%),
    linear-gradient(125deg, #0e2f2d 0%, #123c3a 48%, #16534f 100%);
  color: #fff;
  padding: 74px 0 92px;
}
.hero-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(2px);
  pointer-events: none;
}
.glow-a {
  width: 360px;
  height: 360px;
  right: 8%;
  top: -110px;
  background: radial-gradient(circle, rgba(233, 120, 61, 0.24), transparent 68%);
}
.glow-b {
  width: 460px;
  height: 460px;
  left: -160px;
  bottom: -230px;
  background: radial-gradient(circle, rgba(58, 170, 156, 0.2), transparent 68%);
}
.bridge-art {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  width: 100%;
  height: 320px;
}
.hero-inner {
  position: relative;
  z-index: 2;
  display: grid;
  grid-template-columns: 1.2fr 0.8fr;
  gap: 56px;
  align-items: center;
}
.hero-badge {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 7px 14px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.09);
  border: 1px solid rgba(255, 255, 255, 0.16);
  color: #dff5f0;
}
.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #5ee2b3;
  box-shadow: 0 0 0 5px rgba(94, 226, 179, 0.15);
}
.hero-copy h1 {
  margin: 24px 0 20px;
  font-size: clamp(40px, 4.6vw, 62px);
  line-height: 1.16;
  letter-spacing: -0.04em;
  font-weight: 900;
}
.hero-copy h1 em {
  font-style: normal;
  background: linear-gradient(90deg, #ffc596, #e9783d);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.hero-lead {
  font-size: 16px;
  line-height: 1.8;
  color: rgba(255, 255, 255, 0.76);
  max-width: 580px;
  margin: 0 0 22px;
}
.principle-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.principle-tags span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.08);
  color: #e8f7f3;
}
.principle-tags .el-icon {
  color: #78e0c5;
}
.hero-cta {
  display: flex;
  gap: 14px;
  margin-top: 32px;
}
.hero-btn {
  padding: 0 30px;
  height: 50px;
  font-size: 16px;
  font-weight: 800;
}
.hero-glass-btn {
  height: 50px;
  padding: 0 24px;
  border-radius: 12px;
  color: #fff !important;
  background: rgba(255, 255, 255, 0.1) !important;
  border: 1px solid rgba(255, 255, 255, 0.26) !important;
  font-size: 15px;
  backdrop-filter: blur(8px);
}
.hero-glass-btn:hover {
  background: rgba(255, 255, 255, 0.18) !important;
}
.hero-boundary {
  margin-top: 18px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.5);
}
.hero-ledger {
  padding: 26px;
  border-radius: 26px;
  background: linear-gradient(160deg, rgba(255, 255, 255, 0.13), rgba(255, 255, 255, 0.06));
  border: 1px solid rgba(255, 255, 255, 0.18);
  backdrop-filter: blur(20px);
  box-shadow: 0 32px 64px -24px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.2);
}
.ledger-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-bottom: 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.12);
}
.ledger-head strong {
  font-size: 15px;
  margin-left: 8px;
}
.live-tag {
  font-size: 10px;
  font-weight: 800;
  color: #78e0c5;
  background: rgba(94, 226, 179, 0.12);
  padding: 3px 7px;
  border-radius: 6px;
}
.live-tag i {
  display: inline-block;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #5ee2b3;
  margin-right: 4px;
}
.ledger-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-top: 18px;
}
.ledger-grid > div {
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(9, 35, 34, 0.28);
}
.ledger-grid span {
  display: block;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.66);
}
.ledger-grid strong {
  display: block;
  font-size: 32px;
  margin: 6px 0 4px;
  color: #fff;
}
.ledger-grid small {
  font-size: 11px;
  color: #8de3ca;
}
.ledger-bars {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.ledger-bars .progress-row {
  color: rgba(255, 255, 255, 0.72);
}
.ledger-bars .progress-row strong {
  color: #fff;
}
.ledger-track {
  height: 7px;
  background: rgba(255, 255, 255, 0.12);
  border-radius: 99px;
  overflow: hidden;
}
.ledger-track span {
  display: block;
  height: 100%;
  border-radius: inherit;
}
.ledger-track .green { background: linear-gradient(90deg, #38b599, #7ae6c7); }
.ledger-track .orange { background: linear-gradient(90deg, #e9783d, #ffb27a); }
.ledger-funnel {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 22px;
  padding: 14px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.07);
  color: rgba(255, 255, 255, 0.6);
}
.ledger-funnel > div {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex: 1;
}
.ledger-funnel b {
  font-size: 22px;
  color: #fff;
}
.ledger-funnel span {
  font-size: 11px;
  color: rgba(255, 255, 255, 0.65);
}
.ledger-note {
  margin-top: 14px;
  font-size: 11.5px;
  color: rgba(255, 255, 255, 0.58);
}
.metrics-wrap {
  position: relative;
  z-index: 5;
  margin-top: -38px;
}
.metrics-ribbon {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
  padding: 22px 26px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid rgba(20, 42, 51, 0.08);
  box-shadow: 0 20px 44px -20px rgba(18, 60, 58, 0.25);
  backdrop-filter: blur(14px);
}
.metric-item {
  display: flex;
  align-items: center;
  gap: 14px;
}
.metric-icon {
  width: 50px;
  height: 50px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 23px;
  flex-shrink: 0;
}
.metric-icon.green { color: #176b63; background: #e8f6f2; }
.metric-icon.blue { color: #2d6da3; background: #eaf3fb; }
.metric-icon.orange { color: #e9783d; background: #fff0e7; }
.metric-icon.purple { color: #6d5bb5; background: #f1effb; }
.metric-item small {
  display: block;
  font-size: 12px;
  color: #687b82;
}
.metric-item strong {
  display: block;
  font-size: 27px;
  font-weight: 850;
  line-height: 1.25;
  color: #142a33;
}
.metric-item em {
  font-style: normal;
  font-size: 12px;
  font-weight: 500;
  color: #7a8b91;
  margin-left: 4px;
}
.event-section {
  padding-top: 54px;
}
.event-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
}
.event-card {
  border-radius: 22px;
  overflow: hidden;
  background: #fff;
  border: 1px solid var(--line);
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  transition: transform 0.22s ease, box-shadow 0.22s ease;
}
.event-card:hover {
  transform: translateY(-3px);
  box-shadow: var(--shadow-md);
}
.event-cover {
  height: 168px;
  position: relative;
  background: linear-gradient(135deg, #123c3a, #21877c);
  color: #fff;
}
.event-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.event-cover-shade {
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(0, 0, 0, 0.25), rgba(8, 33, 36, 0.78));
}
.event-badges {
  position: absolute;
  top: 12px;
  left: 12px;
  right: 12px;
  display: flex;
  justify-content: space-between;
}
.official-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 700;
  padding: 3px 9px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.92);
  color: #176b63;
}
.level-badge {
  font-size: 11px;
  padding: 3px 9px;
  border-radius: 99px;
  background: rgba(233, 120, 61, 0.9);
  color: #fff;
  font-weight: 700;
}
.event-title-wrap {
  position: absolute;
  left: 18px;
  right: 18px;
  bottom: 14px;
}
.event-region {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.75);
}
.event-title-wrap h3 {
  margin: 4px 0 0;
  font-size: 19px;
  line-height: 1.35;
}
.event-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 18px;
  font-size: 12px;
  color: #687b82;
}
.event-foot b {
  color: #142a33;
  font-size: 14px;
}
.event-arrow {
  color: #176b63;
}
.ranking-section {
  background: linear-gradient(180deg, transparent, #eef3f3 45%, transparent);
}
.view-switch {
  background: #fff;
  padding: 4px;
  border-radius: 12px;
  border: 1px solid var(--line);
}
.rank-panel-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.rank-heading {
  display: flex;
  align-items: center;
  gap: 12px;
}
.rank-flame {
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: #fff0e7;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 21px;
}
.rank-flame.date {
  background: #e9f5f1;
}
.rank-heading strong {
  display: block;
  font-size: 18px;
}
.rank-heading small {
  font-size: 12px;
  color: #7a8b91;
}
.metric-tabs {
  display: flex;
  gap: 8px;
  margin: 16px 0 12px;
}
.metric-tabs button {
  border: 1px solid transparent;
  background: #f3f6f6;
  color: #53686f;
  padding: 6px 13px;
  border-radius: 99px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.metric-tabs button.active {
  background: #eaf5f3;
  color: #176b63;
  border-color: rgba(23, 107, 99, 0.2);
}
.date-filter-row {
  display: flex;
  gap: 10px;
  margin: 16px 0 12px;
}
.date-range {
  flex: 1;
}
.rank-list {
  min-height: 330px;
}
.rank-row {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 8px;
  border-bottom: 1px solid #f0f4f4;
  cursor: pointer;
  border-radius: 10px;
}
.rank-row:hover {
  background: #f7fafa;
}
.rank-no {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  background: #eef3f3;
  color: #64777e;
  font-weight: 800;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rank-no.top-1 { background: linear-gradient(135deg, #ff9a5a, #e96b2c); color: #fff; }
.rank-no.top-2 { background: linear-gradient(135deg, #2d9c8b, #176b63); color: #fff; }
.rank-no.top-3 { background: linear-gradient(135deg, #69a5c4, #417b9c); color: #fff; }
.rank-info {
  flex: 1;
  min-width: 0;
}
.rank-info strong {
  display: block;
  font-size: 13.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.rank-info > span {
  display: block;
  font-size: 11.5px;
  color: #7a8b91;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.rank-bar {
  height: 3px;
  background: #f1f4f4;
  border-radius: 99px;
  margin-top: 7px;
  overflow: hidden;
}
.rank-bar i {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, #e9783d, #ffb27a);
  border-radius: inherit;
}
.rank-bar.green i {
  background: linear-gradient(90deg, #176b63, #51bfa6);
}
.rank-value {
  text-align: right;
  min-width: 74px;
}
.rank-value b {
  font-size: 19px;
  margin-right: 4px;
}
.rank-value small {
  font-size: 11px;
  color: #7a8b91;
}
.delta,
.trend-text {
  display: block;
  font-size: 11px;
  color: #2d8a6e;
}
.urgent-section {
  padding-top: 40px;
}
.demands-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
  min-height: 200px;
}
.mechanism-section {
  padding: 72px 0;
  background:
    radial-gradient(circle at 90% 10%, rgba(233, 120, 61, 0.08), transparent 32%),
    linear-gradient(180deg, #f7f6f2, #eef5f3);
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
}
.mechanism-layout {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 40px;
  align-items: center;
}
.mech-intro {
  color: #5d7279;
  margin: 12px 0 22px;
  font-size: 15px;
}
.mech-steps {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.mech-step {
  display: flex;
  gap: 16px;
  padding: 16px 18px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid rgba(20, 42, 51, 0.07);
}
.mech-no {
  font-size: 24px;
  font-weight: 900;
  color: rgba(23, 107, 99, 0.3);
  line-height: 1.1;
}
.mech-step h4 {
  margin: 0 0 4px;
  font-size: 15px;
  color: #142a33;
}
.mech-step p {
  margin: 0;
  font-size: 13px;
  color: #64777e;
}
.funnel-visual-card {
  box-shadow: var(--shadow-md);
}
.funnel-legend-note {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: center;
  font-size: 11.5px;
  color: #64777e;
  padding-top: 8px;
  border-top: 1px dashed var(--line-strong);
}
.funnel-legend-note i {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 5px;
}
.portal-entry-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}
.portal-card {
  position: relative;
  padding: 34px;
  border-radius: 26px;
  background: linear-gradient(140deg, #ffffff, #edf7f4);
  border: 1px solid rgba(23, 107, 99, 0.14);
  box-shadow: var(--shadow-md);
}
.portal-card.transparency-card {
  background: linear-gradient(140deg, #ffffff, #fbf2eb);
  border-color: rgba(233, 120, 61, 0.16);
}
.portal-icon {
  width: 56px;
  height: 56px;
  border-radius: 18px;
  background: #176b63;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 18px;
}
.portal-icon.orange {
  background: #e9783d;
}
.portal-card h3 {
  margin: 0 0 12px;
  font-size: 25px;
  letter-spacing: -0.02em;
}
.portal-card p {
  color: #5d7279;
  line-height: 1.75;
  margin: 0;
}
.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 18px 0 22px;
}
.tag-row span {
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.9);
  color: #176b63;
  border: 1px solid rgba(23, 107, 99, 0.14);
  font-weight: 600;
}
.portal-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.ml-6 { margin-left: 6px; }
.mr-6 { margin-right: 6px; }
.shrink-0 { flex-shrink: 0; }
@media (max-width: 1080px) {
  .hero-inner { grid-template-columns: 1fr; gap: 34px; }
  .metrics-ribbon { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .demands-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .event-grid { grid-template-columns: 1fr 1fr; }
  .mechanism-layout { grid-template-columns: 1fr; }
}
@media (max-width: 768px) {
  .hero-section { padding: 48px 0 78px; }
  .metrics-ribbon { grid-template-columns: 1fr 1fr; gap: 14px; padding: 18px; }
  .metric-item { flex-direction: column; align-items: flex-start; gap: 8px; }
  .metric-item strong { font-size: 22px; }
  .demands-grid, .event-grid, .portal-entry-grid { grid-template-columns: 1fr; }
  .date-filter-row { flex-direction: column; }
  .date-range { width: 100% !important; }
}
</style>
