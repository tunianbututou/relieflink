<template>
  <div>
    <div class="page-head">
      <div>
        <h2>非核心协助草稿</h2>
        <p>志愿者可在白名单内发起代报需求与到货清点草稿，正式提交与库存过账由权责主体完成。</p>
      </div>
    </div>

    <div class="boundary-hero mb-20">
      <div class="boundary-icon"><el-icon :size="26"><Lock /></el-icon></div>
      <div>
        <h3>权限声明：仅可发起非核心协助草稿，不能初审 / 批复 / 最终过账</h3>
        <p>您在协助过程中创建的内容均带有“代报”或“清点草稿”标记。需求草稿须由需求归属方确认（owner_confirm）后方可提交审核；到货清点草稿须由仓库指定责任人复核确认后才计入库存。志愿者永不接触初审、批复、库存过账等核心按钮。</p>
      </div>
    </div>

    <div class="grid-2 mb-20">
      <div class="panel draft-card">
        <div class="draft-icon green"><el-icon :size="22"><DocumentAdd /></el-icon></div>
        <h4>代报需求草稿</h4>
        <p>帮助不熟悉线上操作的受灾点位、村委会或基层机构代填物资需求。保存后生成 <strong>DRAFT（代报草稿）</strong>，自动标记为代报，不会直接上架。</p>
        <div class="draft-flow">
          <span>志愿者填写草稿</span><i>→</i><span>需求归属方确认</span><i>→</i><span>正式提交初审</span>
        </div>
        <el-button type="primary" round size="large" @click="demandDrawer = true">
          <el-icon class="mr-6"><Plus /></el-icon>发起代报需求草稿
        </el-button>
      </div>

      <div class="panel draft-card">
        <div class="draft-icon orange"><el-icon :size="22"><Box /></el-icon></div>
        <h4>到货清点草稿</h4>
        <p>协助仓库现场清点到货车辆物资、登记数量与破损情况并保存草稿。<strong>清点草稿不会增加库存</strong>，必须由仓库指定责任人复核确认过账。</p>
        <div class="draft-flow">
          <span>志愿者录入清点</span><i>→</i><span>仓库责任人复核</span><i>→</i><span>确认过账入库存</span>
        </div>
        <el-button type="primary" plain round size="large" @click="inboundDialog = true">
          <el-icon class="mr-6"><EditPen /></el-icon>创建到货清点草稿
        </el-button>
      </div>
    </div>

    <div class="panel">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="我的代报需求草稿" name="demands">
          <div class="flex-between mb-16">
            <span class="text-muted fs-13">展示当前账号创建的草稿（含待归属方确认记录）</span>
            <el-button size="small" round :icon="Refresh" @click="fetchDraftDemands">刷新列表</el-button>
          </div>
          <el-table v-loading="loadingDemands" :data="myDraftDemands" style="width: 100%">
            <el-table-column prop="title" label="需求标题" min-width="220" show-overflow-tooltip />
            <el-table-column label="状态" width="130">
              <template #default="{ row }"><StatusTag :status="row.status || 'DRAFT'" kind="demand" /></template>
            </el-table-column>
            <el-table-column label="标记" width="110">
              <template #default="{ row }">
                <el-tag v-if="row.is_proxy || row.proxy_by_name || row.is_proxy_draft" type="warning" size="small" round effect="plain">代报草稿</el-tag>
                <span v-else class="fs-12 text-muted">本人草稿</span>
              </template>
            </el-table-column>
            <el-table-column prop="org_name" label="需求机构" min-width="160" show-overflow-tooltip />
            <el-table-column label="创建时间" width="160">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <template #empty>
              <el-empty description="暂无代报需求草稿，点击上方按钮发起协助" :image-size="80" />
            </template>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="到货清点草稿记录" name="inbound">
          <div class="notice-strip mb-16">
            <el-icon color="#176b63" size="18" class="shrink-0"><InfoFilled /></el-icon>
            <div>以下仅展示清点记录与流转状态。志愿者<strong>无法执行确认过账</strong>，所有单据均需仓库指定责任人确认。</div>
          </div>
          <el-table v-loading="loadingInbound" :data="displayedInbound" style="width: 100%">
            <el-table-column label="清点单号" min-width="130">
              <template #default="{ row }">{{ row.code || `RK-${row.id}` }}</template>
            </el-table-column>
            <el-table-column label="仓库" min-width="140">
              <template #default="{ row }">{{ row.warehouse_name || `仓库 #${row.warehouse_id}` }}</template>
            </el-table-column>
            <el-table-column label="物资概要" min-width="200">
              <template #default="{ row }">{{ itemsSummary(row.items) }}</template>
            </el-table-column>
            <el-table-column prop="created_by_name" label="清点填报人" width="120" />
            <el-table-column label="状态" width="135">
              <template #default="{ row }"><StatusTag :status="row.status" kind="inbound" /></template>
            </el-table-column>
            <el-table-column label="过账权限" width="170">
              <template #default="{ row }">
                <el-tag v-if="row.status === 'CONFIRMED'" type="success" size="small" round effect="plain">已由责任人过账</el-tag>
                <el-tag v-else type="info" size="small" round>需仓库责任人确认</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="提交时间" width="160">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <template #empty>
              <el-empty :description="inboundTip" :image-size="80" />
            </template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <DemandFormDrawer v-model="demandDrawer" @success="onDemandCreated" />
    <InboundFormDialog v-model="inboundDialog" :volunteer-mode="true" @success="onInboundCreated" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Lock, DocumentAdd, Box, Plus, EditPen, Refresh, InfoFilled } from '@element-plus/icons-vue'
import { http } from '../../api'
import { authState } from '../../auth'
import StatusTag from '../../components/StatusTag.vue'
import DemandFormDrawer from '../../components/DemandFormDrawer.vue'
import InboundFormDialog from '../../components/InboundFormDialog.vue'
import { fmtTime, fmtNum } from '../../utils/format'

const demandDrawer = ref(false)
const inboundDialog = ref(false)
const activeTab = ref('demands')

const demands = ref<any[]>([])
const inboundList = ref<any[]>([])
const loadingDemands = ref(false)
const loadingInbound = ref(false)
const inboundDenied = ref(false)

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const myDraftDemands = computed(() => {
  const uid = authState.user?.id
  const uname = authState.user?.name
  return demands.value.filter((d) => {
    const isDraftStatus = d.status === 'DRAFT' || d.status === 'RETURNED' || !d.status
    const mine =
      (uid && (String(d.created_by) === String(uid) || String(d.creator_id) === String(uid) || String(d.owner_id) === String(uid))) ||
      (uname && (d.created_by_name === uname || d.creator_name === uname || d.owner_name === uname))
    return isDraftStatus && (mine || d.is_proxy || d.proxy_by_name)
  })
})

const displayedInbound = computed(() => {
  const uname = authState.user?.name
  if (!uname) return inboundList.value
  const mine = inboundList.value.filter((i) => i.created_by_name === uname)
  return mine.length ? mine : inboundList.value
})

const inboundTip = computed(() => {
  if (inboundDenied.value) return '当前身份无仓库单据列表查看权限，您已提交的清点草稿已由系统记录并通知仓库责任人'
  return '暂无到货清点记录，可点击上方“创建到货清点草稿”开始协助'
})

function itemsSummary(items: any) {
  if (!Array.isArray(items) || !items.length) return '—'
  return items.map((it) => `${it.item_name}×${fmtNum(it.qty)}`).join('、')
}

async function fetchDraftDemands() {
  loadingDemands.value = true
  try {
    const res = await http.get('/demands', { params: { page_size: 100 } })
    demands.value = listOf(res.data)
  } catch {
    demands.value = []
  } finally {
    loadingDemands.value = false
  }
}

async function fetchDraftInbound() {
  loadingInbound.value = true
  try {
    const res = await http.get('/warehouse/inbound')
    inboundList.value = listOf(res.data)
    inboundDenied.value = false
  } catch (err: any) {
    inboundList.value = []
    inboundDenied.value = err?.response?.status === 403
  } finally {
    loadingInbound.value = false
  }
}

function onTabChange(name: string | number) {
  if (String(name) === 'inbound') fetchDraftInbound()
}

function onDemandCreated() {
  ElMessage.success('代报需求草稿已保存，请提醒对应需求归属方在“我的需求”中确认并提交')
  fetchDraftDemands()
}

function onInboundCreated() {
  ElMessage.success('到货清点草稿已提交，等待仓库指定责任人复核确认')
  fetchDraftInbound()
}

onMounted(() => {
  fetchDraftDemands()
})
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.boundary-hero { display: flex; gap: 18px; padding: 22px 26px; border-radius: 22px; background: linear-gradient(135deg, #142a33, #1b4645); color: #fff; align-items: flex-start; box-shadow: 0 16px 36px -18px rgba(20, 42, 51, 0.5); }
.boundary-icon { width: 50px; height: 50px; border-radius: 16px; background: rgba(233, 120, 61, 0.2); color: #ffb07c; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.boundary-hero h3 { margin: 0 0 8px; font-size: 19px; color: #fff; }
.boundary-hero p { margin: 0; font-size: 13.5px; color: rgba(255, 255, 255, 0.78); line-height: 1.7; }
.draft-card { display: flex; flex-direction: column; align-items: flex-start; }
.draft-icon { width: 46px; height: 46px; border-radius: 14px; display: flex; align-items: center; justify-content: center; margin-bottom: 12px; }
.draft-icon.green { background: #eaf6f2; color: #176b63; }
.draft-icon.orange { background: #fff2e8; color: #e9783d; }
.draft-card h4 { margin: 0 0 8px; font-size: 18px; color: #142a33; }
.draft-card p { margin: 0 0 14px; font-size: 13.5px; color: #5f737a; line-height: 1.7; }
.draft-flow { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 10px 12px; background: #f7f9f9; border-radius: 12px; margin-bottom: 18px; font-size: 12px; color: #3f5b61; width: 100%; }
.draft-flow i { font-style: normal; color: #e9783d; font-weight: 800; }
.shrink-0 { flex-shrink: 0; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.mr-6 { margin-right: 6px; }
</style>
