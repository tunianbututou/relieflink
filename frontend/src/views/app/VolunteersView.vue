<template>
  <div>
    <div class="page-head">
      <div>
        <h2>志愿者协作与官方授权核验</h2>
        <p>以“岗位包白名单 + 有效期 + 活动/需求双重审批”管理协作权限；线下官方志愿服务证明独立核验。</p>
      </div>
      <el-button round :icon="Refresh" @click="loadAll">刷新</el-button>
    </div>

    <div class="notice-strip warning mb-20">
      <el-icon color="#e9783d" size="20" class="shrink-0"><Lock /></el-icon>
      <div>
        <strong>核心权限永不下放</strong>
        <p class="m-0 mt-4">无论岗位包等级或线下官方授权是否核验通过，志愿者<strong>永不接管初审、批复、需求上架与仓库最终过账</strong>等核心权限。工时由需求方或管理员确认后计入个人档案与证书。</p>
      </div>
    </div>

    <div class="panel">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="协作任务与审批" name="tasks">
          <div class="flex-between flex-wrap gap-12 mb-16">
            <el-radio-group v-model="taskFilter">
              <el-radio-button value="ALL">全部</el-radio-button>
              <el-radio-button value="ACTIVE">生效中</el-radio-button>
              <el-radio-button value="PENDING">待审批</el-radio-button>
            </el-radio-group>
            <el-button v-if="isVolunteer" type="primary" round @click="activeTab = 'apply'">申请协作岗位</el-button>
          </div>

          <el-table v-loading="loadingTasks" :data="filteredTasks" style="width: 100%">
            <el-table-column label="志愿者 / 事件" min-width="170">
              <template #default="{ row }">
                <strong>{{ row.volunteer_name || row.user_name || '志愿者' }}</strong>
                <div class="text-muted fs-12">{{ row.event_title || '未关联事件' }}</div>
              </template>
            </el-table-column>
            <el-table-column label="岗位包 / 关联需求" min-width="210">
              <template #default="{ row }">
                <el-tag size="small" type="primary" effect="plain" round>{{ row.role_package_label || packageLabel(row.role_package) }}</el-tag>
                <div v-if="row.demand_title" class="text-muted fs-12 mt-4">{{ row.demand_title }}</div>
              </template>
            </el-table-column>
            <el-table-column prop="scope_description" label="协助范围说明" min-width="180" show-overflow-tooltip />
            <el-table-column label="有效期至" width="130">
              <template #default="{ row }">{{ row.valid_until ? fmtTime(row.valid_until, false) : '—' }}</template>
            </el-table-column>
            <el-table-column label="生效状态" width="105">
              <template #default="{ row }"><StatusTag :status="row.effective_status || 'PENDING'" kind="effective" /></template>
            </el-table-column>
            <el-table-column v-if="!isVolunteer || isManager" label="两级审批" min-width="170">
              <template #default="{ row }">
                <div class="fs-12 flex-center gap-8">活动：<StatusTag :status="row.event_status || row.event_approval_status || 'PENDING'" kind="approval" /></div>
                <div class="fs-12 flex-center gap-8 mt-4">需求：<StatusTag :status="row.demand_status || row.demand_approval_status || (row.demand_id ? 'PENDING' : 'NONE')" kind="approval" /></div>
              </template>
            </el-table-column>
            <el-table-column label="工时 / 费用承担" width="135">
              <template #default="{ row }">
                <div><strong class="num">{{ row.hours_logged || row.hours || 0 }}</strong> 小时</div>
                <small class="text-muted">{{ costBearerLabel(row.cost_bearer) }}</small>
              </template>
            </el-table-column>
            <el-table-column v-if="canManageTasks" label="管理操作" width="260" fixed="right">
              <template #default="{ row }">
                <div class="flex flex-wrap gap-8">
                  <el-button size="small" type="primary" plain round :disabled="row.event_status === 'REVOKED'" @click="openReview(row)">审批</el-button>
                  <el-button size="small" type="success" plain round :disabled="row.effective_status !== 'ACTIVE'" @click="openHours(row)">确认工时</el-button>
                  <el-button size="small" type="danger" link :disabled="row.event_status === 'REVOKED'" @click="revokeTask(row)">撤销</el-button>
                </div>
                <div v-if="row.review_comment" class="fs-12 text-muted mt-4" :title="row.review_comment">意见：{{ row.review_comment }}</div>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无志愿协作任务记录" /></template>
          </el-table>
          <p v-if="isVolunteer && !isManager" class="text-muted fs-12 mt-12 m-0">提示：志愿服务工时由需求方或平台管理员核实确认后生效；生效后自动累计至您的成就积分与荣誉证书。</p>
        </el-tab-pane>

        <el-tab-pane v-if="isVolunteer || hasRole('admin')" label="申请协作岗位" name="apply">
          <div class="apply-layout">
            <div class="apply-form">
              <h3 class="mt-0 mb-16">提交岗位协作申请</h3>
              <el-form label-position="top">
                <el-form-item label="所属救援事件" required>
                  <el-select v-model="applyForm.event_id" class="w-full" placeholder="选择参与的救援事件" @change="onApplyEventChange">
                    <el-option v-for="e in events" :key="e.id" :label="e.title" :value="e.id" />
                  </el-select>
                </el-form-item>
                <el-form-item label="关联具体需求（可选，选择后需需求方审批）">
                  <el-select v-model="applyForm.demand_id" clearable filterable class="w-full" placeholder="不选则申请事件级协作岗位">
                    <el-option v-for="d in eventDemands" :key="d.id" :label="d.title" :value="d.id" />
                  </el-select>
                </el-form-item>
                <el-form-item label="岗位包（权限白名单）" required>
                  <el-select v-model="applyForm.role_package" class="w-full" placeholder="选择岗位包">
                    <el-option v-for="p in packageOptions" :key="optionValue(p)" :label="optionLabel(p)" :value="optionValue(p)" />
                  </el-select>
                </el-form-item>
                <el-form-item label="申请协助范围说明" required>
                  <el-input v-model="applyForm.scope_description" type="textarea" :rows="3" placeholder="如：协助本地卸货秩序引导、到货物资清点录入草稿、需求信息走访核实等" />
                </el-form-item>
                <div class="grid-2">
                  <el-form-item label="申请有效期至" required>
                    <el-date-picker v-model="applyForm.valid_until" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" placeholder="选择截止时间" class="w-full" />
                  </el-form-item>
                  <el-form-item label="个人优势 / 说明">
                    <el-input v-model="applyForm.reason" placeholder="如：本地居住、有叉车证等" />
                  </el-form-item>
                </div>
                <el-button type="primary" size="large" round :loading="submittingApply" @click="submitApply">提交协作申请</el-button>
              </el-form>
            </div>
            <div class="package-preview panel-tint">
              <h4 class="mt-0">岗位包权限说明</h4>
              <template v-if="selectedPackage">
                <p class="fs-13 text-muted">{{ selectedPackage.description || '该岗位包明确限定志愿者可协助的事务范围。' }}</p>
                <div class="mb-12">
                  <div class="fs-12 text-muted mb-8">允许权限白名单：</div>
                  <el-tag v-for="perm in packagePermissions(selectedPackage)" :key="perm" size="small" type="success" effect="plain" class="perm-tag" round>{{ perm }}</el-tag>
                  <span v-if="!packagePermissions(selectedPackage).length" class="fs-12 text-muted">按岗位包约定范围执行非核心协助</span>
                </div>
              </template>
              <p v-else class="fs-13 text-muted">请选择岗位包查看可协助的权限白名单。</p>
              <div class="forbid-box">
                <strong>永不开放的核心权限：</strong>
                <ul>
                  <li>需求初审、批复与上架决定</li>
                  <li>库存确认入库与确认出库最终过账</li>
                  <li>线下官方志愿授权核验（仅 admin）</li>
                  <li>用户角色变更与平台审计管理</li>
                </ul>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="志愿者档案与官方授权核验" name="profiles">
          <div v-if="isVolunteer" class="mb-20">
            <div class="flex-between flex-wrap gap-12 mb-12">
              <h3 class="m-0">我的志愿者档案</h3>
              <el-button size="small" type="primary" plain round @click="fillMyProfile">带入当前资料</el-button>
            </div>
            <div class="my-profile-grid mb-16">
              <div v-for="item in myProfileHighlights" :key="item.label" class="profile-pill">
                <span>{{ item.label }}</span>
                <strong>{{ item.value }}</strong>
              </div>
            </div>
            <div class="apply-form">
              <el-form label-position="top">
                <div class="grid-2">
                  <el-form-item label="常驻地区">
                    <el-input v-model="profileForm.home_region" placeholder="如：甘肃省积石山县" />
                  </el-form-item>
                  <el-form-item label="可服务地区（多个地区用逗号分隔）">
                    <el-input v-model="profileForm.service_regions" placeholder="如：积石山县,临夏州,兰州市" />
                  </el-form-item>
                </div>
                <el-form-item label="本地居住 / 属地证明说明">
                  <el-input v-model="profileForm.local_proof" placeholder="如：本地社区居住证明 / 属地村委联系方式" />
                </el-form-item>
                <el-divider content-position="left">线下官方志愿服务证明（选填，提交后由平台核验）</el-divider>
                <div class="grid-2">
                  <el-form-item label="发证官方组织">
                    <el-input v-model="profileForm.official_org" placeholder="如：XX 市志愿服务联合会 / 红十字会" />
                  </el-form-item>
                  <el-form-item label="授权 / 证书编号">
                    <el-input v-model="profileForm.auth_no" placeholder="官方线下登记编号" />
                  </el-form-item>
                </div>
                <div class="grid-2">
                  <el-form-item label="授权范围">
                    <el-input v-model="profileForm.auth_scope" placeholder="如：应急物资搬运、现场引导" />
                  </el-form-item>
                  <el-form-item label="线下授权有效期至">
                    <el-date-picker v-model="profileForm.auth_valid_until" type="date" value-format="YYYY-MM-DD" class="w-full" />
                  </el-form-item>
                </div>
                <el-form-item label="证明附件链接（可选）">
                  <el-input v-model="profileForm.auth_doc" placeholder="上传后的凭证 URL 或电子证明编号链接" />
                </el-form-item>
                <el-button type="primary" round :loading="savingProfile" @click="submitProfile">保存档案 / 提交线下授权核验</el-button>
              </el-form>
            </div>
          </div>

          <div class="flex-between flex-wrap gap-12 mb-12">
            <h3 class="m-0">志愿者名册（{{ volunteers.length }}）</h3>
            <el-input v-model="profileKeyword" placeholder="搜索姓名 / 地区 / 机构" clearable style="width: 250px" :prefix-icon="Search" />
          </div>

          <el-table v-loading="loadingProfiles" :data="filteredVolunteers" style="width: 100%">
            <el-table-column label="姓名 / 属地" min-width="150">
              <template #default="{ row }">
                <strong>{{ row.name || row.user_name || '—' }}</strong>
                <div class="text-muted fs-12">{{ row.home_region || row.region || '属地待补充' }}</div>
              </template>
            </el-table-column>
            <el-table-column label="可服务地区" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">{{ regionsText(row.service_regions) }}</template>
            </el-table-column>
            <el-table-column label="本地身份核验" width="115">
              <template #default="{ row }">
                <el-tag size="small" :type="localStatusType(row.local_status)" round>{{ localStatusLabel(row.local_status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="官方线下授权状态" width="160">
              <template #default="{ row }">
                <StatusTag :status="row.official_status || 'PENDING_OFFICIAL'" kind="official" />
              </template>
            </el-table-column>
            <el-table-column label="发证机构 / 授权编号" min-width="190">
              <template #default="{ row }">
                <div>{{ row.official_org || '—' }}</div>
                <small class="text-muted">{{ row.auth_no || '' }} {{ row.auth_scope ? `· ${row.auth_scope}` : '' }}</small>
              </template>
            </el-table-column>
            <el-table-column label="证明 / 有效期" min-width="165">
              <template #default="{ row }">
                <div v-if="row.auth_doc">
                  <el-link :href="row.auth_doc" target="_blank" type="primary" :underline="false" class="fs-12">查看证明附件</el-link>
                </div>
                <div class="fs-12 text-muted">有效期：{{ row.auth_valid_until ? fmtTime(row.auth_valid_until, false) : '—' }}</div>
              </template>
            </el-table-column>
            <el-table-column label="核验人 / 工时" width="130">
              <template #default="{ row }">
                <div class="fs-12">{{ row.verifier || row.verified_by || '—' }}</div>
                <small class="text-muted">累计 {{ row.hours ?? row.volunteer_hours ?? 0 }} 小时</small>
              </template>
            </el-table-column>
            <el-table-column v-if="hasRole('admin')" label="授权核验" width="170" fixed="right">
              <template #default="{ row }">
                <el-button size="small" type="success" round plain @click="openVerify(row, 'approve')">核验通过</el-button>
                <el-button size="small" type="danger" link @click="openVerify(row, 'revoke')">撤销</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无志愿者档案" /></template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="reviewDialog" title="审批志愿者岗位协作" width="500px">
      <el-form label-position="top">
        <el-form-item label="审批层级">
          <el-radio-group v-model="reviewForm.level">
            <el-radio value="event">活动级审批（event）</el-radio>
            <el-radio value="demand">需求级审批（demand）</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审批决定">
          <el-radio-group v-model="reviewForm.decision">
            <el-radio value="approve">同意通过</el-radio>
            <el-radio value="reject">拒绝</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="审批意见">
          <el-input v-model="reviewForm.comment" type="textarea" :rows="3" placeholder="填写审批意见" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reviewDialog = false">取消</el-button>
        <el-button type="primary" :loading="acting" @click="submitReview">提交审批</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="hoursDialog" title="确认志愿服务工时（需求方 / 管理员）" width="500px">
      <p class="text-muted fs-13 mt-0">为 <strong>{{ currentTask?.volunteer_name || currentTask?.user_name }}</strong> 确认本次协作工时，确认后计入志愿者档案。</p>
      <el-form label-position="top">
        <el-form-item label="确认工时（小时）" required>
          <el-input-number v-model="hoursForm.hours" :min="0.5" :max="24" :step="0.5" class="w-full" />
        </el-form-item>
        <el-form-item label="服务纪实">
          <el-input v-model="hoursForm.task_note" type="textarea" :rows="3" placeholder="实际承担任务、服务时段与表现评价" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="hoursDialog = false">取消</el-button>
        <el-button type="primary" :loading="acting" @click="submitHours">确认工时</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="verifyDialog" :title="verifyForm.decision === 'approve' ? '核验线下官方授权' : '撤销官方授权核验'" width="500px">
      <p class="text-muted fs-13 mt-0">志愿者：<strong>{{ currentVolunteer?.name || currentVolunteer?.user_name }}</strong> · 机构：{{ currentVolunteer?.official_org || '—' }}</p>
      <el-input v-model="verifyForm.note" type="textarea" :rows="3" placeholder="填写核验依据或撤销原因（将写入审计记录）" />
      <template #footer>
        <el-button @click="verifyDialog = false">取消</el-button>
        <el-button :type="verifyForm.decision === 'approve' ? 'success' : 'danger'" :loading="acting" @click="submitVerify">确认提交</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, Lock, Search } from '@element-plus/icons-vue'
import { http, loadMeta, metaState, toastError } from '../../api'
import { authState, hasRole } from '../../auth'
import StatusTag from '../../components/StatusTag.vue'
import { costBearerLabel, fmtTime, optionLabel, optionValue } from '../../utils/format'

const activeTab = ref('tasks')
const isVolunteer = computed(() => hasRole('volunteer'))
const isManager = computed(() => hasRole('demand', 'admin'))
const canManageTasks = computed(() => hasRole('demand', 'admin'))

const tasks = ref<any[]>([])
const events = ref<any[]>([])
const demands = ref<any[]>([])
const volunteers = ref<any[]>([])
const loadingTasks = ref(false)
const loadingProfiles = ref(false)
const taskFilter = ref('ALL')
const profileKeyword = ref('')

const packageOptions = computed(() => {
  const list = metaState.role_packages || []
  if (list.length) return list
  return [
    { value: 'GUIDE', label: '现场引导协助', description: '协助安置点物资分发秩序引导与信息登记', permissions: ['查看需求明细', '登记现场反馈'] },
    { value: 'CHECK_DRAFT', label: '到货清点草稿', description: '协助清点到货物资并创建入库清点草稿（不含过账）', permissions: ['查看关联运单', '提交清点草稿'] },
    { value: 'PROXY_DEMAND', label: '代报需求协助', description: '协助线下受灾点填写代报需求草稿（需归属方确认）', permissions: ['创建代报需求草稿'] },
  ]
})

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const filteredTasks = computed(() => {
  if (taskFilter.value === 'ALL') return tasks.value
  return tasks.value.filter((t) => (t.effective_status || 'PENDING') === taskFilter.value)
})

function packageLabel(code: string) {
  const p = packageOptions.value.find((item: any) => optionValue(item) === code)
  return p ? optionLabel(p) : code || '—'
}

const applyForm = reactive<any>({ event_id: null, demand_id: null, role_package: '', scope_description: '', valid_until: '', reason: '' })
const submittingApply = ref(false)

const eventDemands = computed(() => {
  if (!applyForm.event_id) return demands.value
  return demands.value.filter((d) => String(d.event_id) === String(applyForm.event_id))
})

const selectedPackage = computed(() => packageOptions.value.find((item: any) => optionValue(item) === applyForm.role_package))

function packagePermissions(pkg: any) {
  const p = pkg.permissions || pkg.whitelist || pkg.allowed_permissions || pkg.scopes
  if (Array.isArray(p)) return p.map((x: any) => (typeof x === 'string' ? x : x.label || x.name || String(x)))
  return []
}

function onApplyEventChange() {
  applyForm.demand_id = null
}

async function submitApply() {
  if (!applyForm.event_id || !applyForm.role_package || !applyForm.scope_description.trim() || !applyForm.valid_until) {
    ElMessage.warning('请完整填写事件、岗位包、协助范围与有效期')
    return
  }
  submittingApply.value = true
  try {
    await http.post('/volunteer-tasks', {
      event_id: applyForm.event_id,
      demand_id: applyForm.demand_id || undefined,
      role_package: applyForm.role_package,
      scope_description: applyForm.scope_description,
      valid_until: applyForm.valid_until,
      reason: applyForm.reason || undefined,
    })
    ElMessage.success('协作岗位申请已提交，等待审批后生效')
    applyForm.scope_description = ''
    applyForm.reason = ''
    fetchTasks()
    activeTab.value = 'tasks'
  } catch (err) {
    toastError(err, '提交协作申请失败')
  } finally {
    submittingApply.value = false
  }
}

const reviewDialog = ref(false)
const hoursDialog = ref(false)
const currentTask = ref<any>(null)
const acting = ref(false)
const reviewForm = reactive({ level: 'event', decision: 'approve', comment: '' })
const hoursForm = reactive({ hours: 4, task_note: '' })

function openReview(row: any) {
  currentTask.value = row
  Object.assign(reviewForm, { level: row.demand_id ? 'demand' : 'event', decision: 'approve', comment: '' })
  reviewDialog.value = true
}

async function submitReview() {
  acting.value = true
  try {
    await http.post(`/volunteer-tasks/${currentTask.value.id}/review`, {
      level: reviewForm.level,
      decision: reviewForm.decision,
      comment: reviewForm.comment,
    })
    ElMessage.success('审批结果已提交')
    reviewDialog.value = false
    fetchTasks()
  } catch (err) {
    toastError(err, '审批提交失败')
  } finally {
    acting.value = false
  }
}

async function revokeTask(row: any) {
  try {
    await ElMessageBox.confirm('确认撤销该志愿者的岗位协作授权？撤销后立即失效。', '撤销授权', { type: 'warning' })
  } catch {
    return
  }
  try {
    await http.post(`/volunteer-tasks/${row.id}/revoke`)
    ElMessage.success('已撤销该协作授权')
    fetchTasks()
  } catch (err) {
    toastError(err, '撤销失败')
  }
}

function openHours(row: any) {
  currentTask.value = row
  Object.assign(hoursForm, { hours: 4, task_note: '' })
  hoursDialog.value = true
}

async function submitHours() {
  acting.value = true
  try {
    await http.post(`/volunteer-tasks/${currentTask.value.id}/log-hours`, {
      hours: Number(hoursForm.hours),
      task_note: hoursForm.task_note,
    })
    ElMessage.success('工时确认已提交')
    hoursDialog.value = false
    fetchTasks()
    fetchProfiles()
  } catch (err) {
    toastError(err, '工时确认失败（需需求方或管理员操作）')
  } finally {
    acting.value = false
  }
}

const profileForm = reactive<any>({
  home_region: '',
  service_regions: '',
  local_proof: '',
  official_org: '',
  auth_no: '',
  auth_scope: '',
  auth_valid_until: '',
  auth_doc: '',
})
const savingProfile = ref(false)

const myProfile = computed(() => volunteers.value.find((v) => String(v.user_id || v.id) === String(authState.user?.id)))
const myProfileHighlights = computed(() => {
  const p = myProfile.value
  return [
    { label: '线下官方授权', value: p?.official_status === 'VERIFIED' ? '已核验' : p?.official_status === 'REVOKED' ? '已撤销' : '待官方核验' },
    { label: '本地属地状态', value: localStatusLabel(p?.local_status) },
    { label: '累计志愿工时', value: `${p?.hours ?? p?.volunteer_hours ?? 0} 小时` },
  ]
})

function fillMyProfile() {
  const p = myProfile.value
  if (!p) {
    ElMessage.info('尚未建立档案，可直接在下方填写并保存创建')
    return
  }
  Object.assign(profileForm, {
    home_region: p.home_region || '',
    service_regions: regionsText(p.service_regions),
    local_proof: p.local_proof || '',
    official_org: p.official_org || '',
    auth_no: p.auth_no || '',
    auth_scope: p.auth_scope || '',
    auth_valid_until: p.auth_valid_until ? String(p.auth_valid_until).slice(0, 10) : '',
    auth_doc: p.auth_doc || '',
  })
}

async function submitProfile() {
  if (!profileForm.home_region.trim()) {
    ElMessage.warning('请填写常驻地区')
    return
  }
  savingProfile.value = true
  try {
    const regions = String(profileForm.service_regions || '')
      .split(/[,，、]/)
      .map((s) => s.trim())
      .filter(Boolean)
    await http.post('/volunteers/apply', {
      home_region: profileForm.home_region,
      service_regions: regions.length ? regions : profileForm.service_regions,
      local_proof: profileForm.local_proof,
      official_org: profileForm.official_org,
      auth_no: profileForm.auth_no,
      auth_scope: profileForm.auth_scope,
      auth_valid_until: profileForm.auth_valid_until || undefined,
      auth_doc: profileForm.auth_doc,
    })
    ElMessage.success('志愿者档案已保存；线下授权资料已提交平台核验')
    fetchProfiles()
  } catch (err) {
    toastError(err, '保存档案失败')
  } finally {
    savingProfile.value = false
  }
}

const verifyDialog = ref(false)
const currentVolunteer = ref<any>(null)
const verifyForm = reactive({ decision: 'approve', note: '' })

function openVerify(row: any, decision: string) {
  currentVolunteer.value = row
  verifyForm.decision = decision
  verifyForm.note = ''
  verifyDialog.value = true
}

async function submitVerify() {
  acting.value = true
  try {
    await http.post(`/volunteers/${currentVolunteer.value.id}/verify-official`, {
      decision: verifyForm.decision,
      note: verifyForm.note,
    })
    ElMessage.success(verifyForm.decision === 'approve' ? '已完成官方线下授权核验' : '已撤销该线下授权')
    verifyDialog.value = false
    fetchProfiles()
  } catch (err) {
    toastError(err, '核验操作失败')
  } finally {
    acting.value = false
  }
}

function regionsText(regions: any) {
  if (!regions) return '—'
  if (Array.isArray(regions)) return regions.join('、')
  return String(regions)
}

function localStatusLabel(s: string) {
  const map: Record<string, string> = {
    LOCAL_VERIFIED: '本地已核验',
    VERIFIED: '已核验',
    PENDING: '待本地核验',
    LOCAL_PENDING: '待本地核验',
    UNVERIFIED: '未核验',
    EXTERNAL: '外地支援',
  }
  return map[s] || s || '未核验'
}
function localStatusType(s: string) {
  if (s === 'LOCAL_VERIFIED' || s === 'VERIFIED') return 'success'
  if (s === 'PENDING' || s === 'LOCAL_PENDING') return 'warning'
  return 'info'
}

const filteredVolunteers = computed(() => {
  const kw = profileKeyword.value.trim().toLowerCase()
  if (!kw) return volunteers.value
  return volunteers.value.filter((v) => `${v.name || v.user_name || ''} ${v.home_region || ''} ${v.official_org || ''} ${regionsText(v.service_regions)}`.toLowerCase().includes(kw))
})

async function fetchTasks() {
  loadingTasks.value = true
  try {
    const res = await http.get('/volunteer-tasks')
    tasks.value = listOf(res.data)
  } catch (err) {
    tasks.value = []
    toastError(err, '获取协作任务失败')
  } finally {
    loadingTasks.value = false
  }
}

async function fetchProfiles() {
  loadingProfiles.value = true
  try {
    const res = await http.get('/volunteers')
    volunteers.value = listOf(res.data)
  } catch (err) {
    volunteers.value = []
    toastError(err, '获取志愿者名册失败')
  } finally {
    loadingProfiles.value = false
  }
}

async function fetchEventsAndDemands() {
  const results = await Promise.allSettled([http.get('/events'), http.get('/demands', { params: { page_size: 100 } })])
  if (results[0].status === 'fulfilled') events.value = listOf(results[0].value.data)
  if (results[1].status === 'fulfilled') demands.value = listOf(results[1].value.data)
}

function loadAll() {
  fetchTasks()
  fetchProfiles()
}

onMounted(() => {
  loadMeta().catch(() => {})
  loadAll()
  fetchEventsAndDemands()
  if (events.value.length) applyForm.event_id = events.value[0].id
})
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.shrink-0 { flex-shrink: 0; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.mt-0 { margin-top: 0; }
.mt-4 { margin-top: 4px; }
.mt-12 { margin-top: 12px; }
.mb-8 { margin-bottom: 8px; }
.mb-12 { margin-bottom: 12px; }
.mb-16 { margin-bottom: 16px; }
.mb-20 { margin-bottom: 20px; }
.m-0 { margin: 0; }
.apply-layout { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(280px, 1fr); gap: 24px; align-items: start; }
.apply-form { padding: 6px 4px; }
.panel-tint { background: #f4f9f8; border-radius: 18px; padding: 22px; border: 1px solid rgba(23, 107, 99, 0.12); }
.perm-tag { margin: 0 6px 6px 0; }
.forbid-box { margin-top: 14px; padding: 14px 16px; border-radius: 12px; background: #fff6f2; border: 1px solid rgba(233, 120, 61, 0.25); font-size: 13px; color: #6b4434; }
.forbid-box ul { margin: 8px 0 0; padding-left: 18px; line-height: 1.8; }
.my-profile-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.profile-pill { background: #f6faf9; border-radius: 14px; padding: 14px 18px; border: 1px solid rgba(23, 107, 99, 0.12); display: flex; flex-direction: column; gap: 6px; }
.profile-pill span { font-size: 12px; color: #687b82; }
.profile-pill strong { font-size: 16px; color: #176b63; }
@media (max-width: 960px) {
  .apply-layout { grid-template-columns: 1fr; }
  .my-profile-grid { grid-template-columns: 1fr; }
}
</style>
