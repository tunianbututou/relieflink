<template>
  <div>
    <PublicHeader />

    <section class="page-hero honor-hero">
      <div class="page-container">
        <div class="section-eyebrow">Honor & Certificates</div>
        <h1>荣誉属于每一次真实抵达</h1>
        <p>徽章与捐赠证书均在物资完成签收后发放，记录善意兑现的全过程。任何人都可以通过证书编号公开查验。</p>
      </div>
    </section>

    <div class="page-container honor-body">
      <div class="verify-layout">
        <div class="panel verify-box">
          <div class="flex-center gap-10">
            <span class="stat-icon"><Search /></span>
            <div><h3 class="m-0">捐赠荣誉证书查验</h3><span class="text-muted fs-12">输入证书上的唯一编号进行真伪核验</span></div>
          </div>
          <form class="verify-form mt-20" @submit.prevent="verify">
            <el-input v-model="certNo" size="large" clearable placeholder="请输入证书编号，例如 RL-CERT-..." />
            <el-button type="primary" size="large" native-type="submit" :loading="verifying">公开查验</el-button>
          </form>
          <div v-if="myCerts.length" class="my-cert-chips">
            <span class="text-muted fs-12">我的证书快捷查验：</span>
            <el-button v-for="c in myCerts.slice(0, 3)" :key="c.id" size="small" round plain type="success" @click="certNo = c.cert_no; verify()">{{ c.cert_no }}</el-button>
          </div>
          <div class="notice-strip mt-20">
            <el-icon color="#176b63" class="mt-2 shrink-0"><Lock /></el-icon>
            <div>证书是平台对“已完成签收履约”的公开存证。仅提交认领或仅填写运单号，不会生成捐赠证书。</div>
          </div>
        </div>

        <div v-if="verifyLoading" class="panel"><el-skeleton :rows="6" animated /></div>
        <div v-else-if="verifiedCert" class="cert-paper">
          <div class="flex-between mb-12">
            <span class="pill pill-green"><el-icon><CircleCheckFilled /></el-icon> 公开查验通过</span>
            <span class="text-muted fs-12 num">{{ verifiedCert.cert_no }}</span>
          </div>
          <div class="cert-inner-head">
            <div>
              <div class="cert-org">驰援云桥 · 救灾物资协同与透明履约平台</div>
              <h2>{{ verifiedCert.title || '公益捐赠荣誉证书' }}</h2>
            </div>
            <div class="cert-seal">驰援云桥<br />公益存证</div>
          </div>
          <div class="cert-recipient">致 {{ verifiedCert.donor_name || verifiedCert.user_name || verifiedCert.recipient || '爱心捐赠人' }}</div>
          <p class="cert-text">感谢您驰援救灾一线。您捐赠的物资已核验签收，特发此证，以资纪念。</p>
          <div class="cert-detail-box">
            <strong>{{ verifiedCert.demand_title || '救灾物资驰援专项' }}</strong>
            <p>{{ verifiedCert.summary || '所捐物资已完成签收并纳入公开履约记录' }}</p>
          </div>
          <div class="cert-meta-row">
            <span>查验码：{{ verifiedCert.verify_code || '—' }}</span>
            <span>签发日期：{{ fmtTime(verifiedCert.issued_at, false) }}</span>
          </div>
          <div class="flex-end mt-12">
            <el-button type="primary" plain size="small" @click="downloadCert(verifiedCert)">下载证书 PDF</el-button>
          </div>
        </div>
        <div v-else class="panel cert-placeholder">
          <el-result v-if="notFound" icon="warning" title="未查询到该证书" sub-title="请核对证书编号是否输入完整；刚签收的物资证书可能在系统结算后生成。" />
          <div v-else class="placeholder-inner">
            <div class="cert-watermark">证</div>
            <h4>证书公开查验区</h4>
            <p>输入证书编号后，核验结果、签发机构、关联需求与发放日期将在此处展示。</p>
          </div>
        </div>
      </div>

      <div v-if="authState.token" class="my-achievement-banner mt-24">
        <div class="flex-center gap-16">
          <div class="banner-medal"><el-icon :size="30"><Trophy /></el-icon></div>
          <div>
            <strong>{{ authState.user?.name }}，感谢您的持续善意</strong>
            <p>当前积分 {{ fmtNum(myAchievement.points ?? authState.user?.points) }} · 已获徽章 {{ earnedBadgeCount }} 枚 · 志愿工时 {{ myAchievement.volunteer_hours ?? authState.user?.volunteer_hours ?? 0 }} 小时</p>
          </div>
        </div>
        <el-button type="primary" round @click="router.push('/app/certificates')">进入我的成就与证书</el-button>
      </div>

      <section class="mt-32">
        <div class="section-head">
          <div>
            <div class="section-eyebrow">Recognition Wall</div>
            <h2 class="section-title">实时荣誉墙</h2>
            <p class="section-subtitle">最近被授予公益徽章的爱心行动瞬间</p>
          </div>
        </div>
        <div v-if="wall.recent_badges?.length" class="badge-feed-grid">
          <div v-for="(b, idx) in wall.recent_badges.slice(0, 8)" :key="idx" class="badge-feed-card">
            <div class="badge-glyph"><el-icon :size="24"><Medal /></el-icon></div>
            <div>
              <strong>{{ b.badge_name || b.name || b.badge?.name || '公益之星徽章' }}</strong>
              <p>{{ b.user_name || b.donor_name || b.recipient_name || '爱心用户' }} 获得</p>
              <small class="text-muted">{{ fmtTime(b.earned_at || b.created_at) }}</small>
            </div>
          </div>
        </div>
        <div v-else class="panel"><el-empty description="荣誉墙正在积累第一批真实履约故事" :image-size="70" /></div>
      </section>

      <div class="grid-2 mt-24">
        <div class="panel rank-board">
          <div class="flex-between mb-16">
            <h3 class="m-0">爱心物资贡献榜</h3>
            <span class="pill pill-orange">以签收履约计</span>
          </div>
          <div v-for="(d, idx) in wall.donors || []" :key="idx" class="person-rank-row">
            <span class="rank-medal" :class="`r${Number(idx) + 1}`">{{ Number(idx) + 1 }}</span>
            <div class="flex-1">
              <strong>{{ d.name }}</strong>
              <div v-if="d.tag" class="text-muted fs-12">{{ d.tag }}</div>
            </div>
            <div class="rank-num"><b class="num">{{ d.value }}</b><small>{{ d.unit || '' }}</small></div>
          </div>
          <el-empty v-if="!(wall.donors || []).length" description="暂无捐赠排行数据" :image-size="60" />
        </div>

        <div class="panel rank-board">
          <div class="flex-between mb-16">
            <h3 class="m-0">志愿者工时贡献榜</h3>
            <span class="pill pill-green">官方授权核验</span>
          </div>
          <div v-for="(v, idx) in wall.volunteers || []" :key="idx" class="person-rank-row">
            <span class="rank-medal green" :class="`r${Number(idx) + 1}`">{{ Number(idx) + 1 }}</span>
            <div class="flex-1">
              <strong>{{ v.name }} <small class="text-muted region">{{ v.region || '' }}</small></strong>
              <div class="badge-mini-list">
                <span v-for="(bg, bi) in (Array.isArray(v.badges) ? v.badges : []).slice(0, 3)" :key="bi" class="pill">{{ typeof bg === 'string' ? bg : bg.name || bg.badge_name }}</span>
              </div>
            </div>
            <div class="rank-num"><b class="num text-green">{{ v.hours }}</b><small>小时</small></div>
          </div>
          <el-empty v-if="!(wall.volunteers || []).length" description="暂无志愿工时数据" :image-size="60" />
        </div>
      </div>
    </div>

    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { http } from '../api'
import { authState } from '../auth'
import { fmtNum, fmtTime } from '../utils/format'
import { downloadCertificatePdf } from '../utils/certificatePdf'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'

const route = useRoute()
const router = useRouter()
const certNo = ref(String(route.query.cert_no || ''))
const verifying = ref(false)
const verifyLoading = ref(false)
const notFound = ref(false)
const verifiedCert = ref<any>(null)
const wall = ref<any>({ recent_badges: [], donors: [], volunteers: [] })
const myAchievement = ref<any>({})
const myCerts = computed(() => myAchievement.value.certificates || [])
const earnedBadgeCount = computed(() => (myAchievement.value.badges || []).filter((b: any) => b.earned).length)

async function verify() {
  const no = certNo.value.trim()
  if (!no) {
    ElMessage.warning('请输入证书编号')
    return
  }
  verifying.value = true
  verifyLoading.value = true
  notFound.value = false
  verifiedCert.value = null
  try {
    const res = await http.get(`/verify-certificate/${encodeURIComponent(no)}`)
    const data = res.data?.certificate || res.data?.data || res.data || {}
    if (data.valid === false) notFound.value = true
    else verifiedCert.value = data
  } catch (err: any) {
    if (err?.response?.status === 404) notFound.value = true
    else notFound.value = true
  } finally {
    verifying.value = false
    verifyLoading.value = false
  }
}

function downloadCert(cert: any) {
  downloadCertificatePdf(cert, cert.donor_name || authState.user?.name || '爱心捐赠人')
  ElMessage.success('证书 PDF 已开始下载')
}

onMounted(async () => {
  http.get('/achievements/wall').then((res) => (wall.value = res.data || wall.value)).catch(() => undefined)
  if (authState.token) {
    http.get('/achievements/me').then((res) => (myAchievement.value = res.data || {})).catch(() => undefined)
  }
  if (certNo.value) verify()
})
</script>

<style scoped>
.honor-hero {
  background:
    radial-gradient(circle at 85% 20%, rgba(214, 166, 82, 0.2), transparent 32%),
    linear-gradient(135deg, #eef7f4 0%, #faf6ec 70%, #f7f6f2 100%);
}
.honor-body {
  padding: 34px 0 20px;
}
.verify-layout {
  display: grid;
  grid-template-columns: 0.9fr 1.1fr;
  gap: 24px;
  align-items: stretch;
}
.verify-box h3 {
  font-size: 19px;
}
.verify-form {
  display: flex;
  gap: 10px;
}
.my-cert-chips {
  margin-top: 12px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.cert-paper h2 {
  margin: 8px 0 0;
  font-size: 28px;
  font-family: 'Songti SC', 'STSong', serif;
  color: #123c3a;
  letter-spacing: 0.04em;
}
.cert-inner-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  border-bottom: 1px solid rgba(181, 141, 76, 0.25);
  padding-bottom: 18px;
}
.cert-org {
  font-size: 12px;
  font-weight: 700;
  color: #176b63;
}
.cert-recipient {
  margin-top: 22px;
  font-size: 20px;
  font-weight: 800;
  color: #176b63;
}
.cert-text {
  color: #4c626a;
  line-height: 1.8;
}
.cert-detail-box {
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(255, 247, 237, 0.85);
  margin: 14px 0;
}
.cert-detail-box p {
  margin: 4px 0 0;
  font-size: 13px;
  color: #6c6359;
}
.cert-meta-row {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: #687b82;
}
.cert-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 350px;
}
.placeholder-inner {
  text-align: center;
  max-width: 320px;
}
.cert-watermark {
  width: 86px;
  height: 86px;
  border-radius: 50%;
  margin: 0 auto 14px;
  border: 2px dashed rgba(181, 141, 76, 0.4);
  color: rgba(181, 141, 76, 0.7);
  font-family: serif;
  font-size: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.placeholder-inner p {
  color: #7a8b91;
  font-size: 13px;
}
.my-achievement-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding: 22px 28px;
  border-radius: 22px;
  background: linear-gradient(135deg, #123c3a, #176b63);
  color: #fff;
  box-shadow: var(--shadow-md);
}
.my-achievement-banner strong {
  font-size: 18px;
}
.my-achievement-banner p {
  margin: 4px 0 0;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.74);
}
.banner-medal {
  width: 54px;
  height: 54px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.14);
  color: #ffd39f;
  display: flex;
  align-items: center;
  justify-content: center;
}
.badge-feed-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}
.badge-feed-card {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 16px;
  border-radius: 18px;
  background: #fff;
  border: 1px solid var(--line);
  box-shadow: var(--shadow-xs);
}
.badge-glyph {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: linear-gradient(135deg, #fff1dc, #ffe0be);
  color: #d97a28;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.badge-feed-card strong {
  font-size: 14px;
}
.badge-feed-card p {
  margin: 3px 0;
  font-size: 12px;
  color: #687b82;
}
.badge-feed-card small {
  font-size: 11px;
}
.person-rank-row {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 13px 6px;
  border-bottom: 1px solid #f0f4f4;
}
.person-rank-row:last-child { border-bottom: none; }
.rank-medal {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: #f1f5f5;
  color: #61757c;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rank-medal.r1 { background: #ffe8d6; color: #c85c1d; }
.rank-medal.r2 { background: #eaf2f5; color: #3d738c; }
.rank-medal.r3 { background: #f4efe7; color: #8b6b3d; }
.rank-medal.green.r1 { background: #def4ec; color: #176b63; }
.rank-num b {
  font-size: 21px;
  margin-right: 5px;
}
.rank-num small {
  font-size: 12px;
  color: #7a8b91;
}
.region {
  font-weight: 400;
  font-size: 12px;
}
.badge-mini-list {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 5px;
}
.badge-mini-list .pill {
  font-size: 10.5px;
  padding: 2px 7px;
}
.m-0 { margin: 0; }
.mt-2 { margin-top: 2px; }
.mt-32 { margin-top: 34px; }
.flex-end { display: flex; justify-content: flex-end; }
.fs-12 { font-size: 12px; }
.shrink-0 { flex-shrink: 0; }
.flex-1 { flex: 1; }
@media (max-width: 1080px) {
  .verify-layout { grid-template-columns: 1fr; }
  .badge-feed-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .verify-form { flex-direction: column; }
  .badge-feed-grid { grid-template-columns: 1fr; }
}
</style>
