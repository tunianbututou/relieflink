<template>
  <div>
    <div class="page-head">
      <div>
        <h2>用户治理与审计中心</h2>
        <p>平台级角色与机构核验总览、志愿者线下官方授权核验、关键操作审计日志查询（仅平台管理员可见）。</p>
      </div>
      <el-button round :icon="Refresh" :loading="loadingUsers || loadingLogs" @click="loadAll">刷新数据</el-button>
    </div>

    <div class="notice-strip danger mb-20">
      <el-icon color="#d95745" size="20" class="shrink-0"><Lock /></el-icon>
      <div>
        <strong>管理员专属治理边界</strong>
        <p class="m-0 mt-4">管理员可管理平台审核、仓储协同与线下授权核验，但所有敏感操作均自动写入审计日志，接受社会监督与数据追溯。</p>
      </div>
    </div>

    <div class="panel">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="用户与机构角色概览" name="users">
          <div class="role-dist mb-20">
            <div v-for="r in roleStats" :key="r.role" class="role-box">
              <span>{{ r.label }}</span>
              <strong class="num">{{ r.count }}</strong>
            </div>
          </div>

          <div class="filter-bar mb-16">
            <el-input v-model="userFilters.keyword" placeholder="搜索姓名 / 账号 / 手机号 / 机构" clearable style="width: 280px" :prefix-icon="Search" @keyup.enter="fetchUsers" @clear="fetchUsers" />
            <el-select v-model="userFilters.role" clearable placeholder="按角色筛选" style="width: 190px" @change="fetchUsers">
              <el-option v-for="r in allRoles" :key="r.value" :label="r.label" :value="r.value" />
            </el-select>
            <el-button type="primary" round @click="fetchUsers">查询</el-button>
          </div>

          <el-table v-loading="loadingUsers" :data="users" style="width: 100%">
            <el-table-column label="用户 / 账号" min-width="170">
              <template #default="{ row }">
                <div class="flex-center gap-8">
                  <strong>{{ row.name || '—' }}</strong>
                  <el-tag v-if="row.verified" size="small" type="success" effect="plain" round>已核验</el-tag>
                </div>
                <small class="text-muted">{{ row.account || '' }} {{ row.phone ? `· ${row.phone}` : '' }}</small>
              </template>
            </el-table-column>
            <el-table-column label="角色" min-width="200">
              <template #default="{ row }">
                <div class="flex flex-wrap gap-8">
                  <el-tag v-for="r in row.roles || []" :key="r" size="small" :type="roleTagType(r)" effect="light" round>{{ roleLabel(r) }}</el-tag>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="org_name" label="所属机构" min-width="180" show-overflow-tooltip>
              <template #default="{ row }">{{ row.org_name || '个人 / 未绑定机构' }}</template>
            </el-table-column>
            <el-table-column label="积分 / 信用分" width="130">
              <template #default="{ row }">
                <span class="num">{{ fmtNum(row.points) }}</span> / <span class="num">{{ row.credit_score ?? '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="注册时间" width="165">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <template #empty><el-empty description="未查询到匹配用户" /></template>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="志愿者官方授权核验" name="volunteers">
          <div class="flex-between flex-wrap gap-12 mb-16">
            <p class="text-muted fs-13 m-0">仅核验志愿者提交的线下官方机构证明（如志愿服务联合会、红十字会发证），不改变其平台核心权限边界。</p>
            <el-button size="small" round plain @click="router.push('/app/volunteers')">前往完整志愿者协作页 →</el-button>
          </div>
          <el-table v-loading="loadingVols" :data="volunteers" style="width: 100%">
            <el-table-column label="志愿者" min-width="130">
              <template #default="{ row }"><strong>{{ row.name || row.user_name }}</strong></template>
            </el-table-column>
            <el-table-column prop="official_org" label="线下发证机构" min-width="180">
              <template #default="{ row }">{{ row.official_org || '—' }}</template>
            </el-table-column>
            <el-table-column prop="auth_no" label="授权编号" min-width="150">
              <template #default="{ row }">{{ row.auth_no || '—' }}</template>
            </el-table-column>
            <el-table-column prop="auth_scope" label="授权范围" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.auth_scope || '—' }}</template>
            </el-table-column>
            <el-table-column label="证明附件" width="110">
              <template #default="{ row }">
                <el-link v-if="row.auth_doc" :href="row.auth_doc" target="_blank" type="primary" :underline="false">查看证明</el-link>
                <span v-else class="text-muted fs-12">无附件</span>
              </template>
            </el-table-column>
            <el-table-column label="核验状态" width="160">
              <template #default="{ row }"><StatusTag :status="row.official_status || 'PENDING_OFFICIAL'" kind="official" /></template>
            </el-table-column>
            <el-table-column label="操作" width="175" fixed="right">
              <template #default="{ row }">
                <el-button size="small" type="success" plain round @click="openVerify(row, 'approve')">核验通过</el-button>
                <el-button size="small" type="danger" link @click="openVerify(row, 'revoke')">撤销</el-button>
              </template>
            </el-table-column>
            <template #empty><el-empty description="暂无志愿者授权申请" /></template>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="审计日志" name="audit">
          <div class="filter-bar mb-16">
            <el-input v-model="logFilters.user_name" placeholder="操作人姓名" clearable style="width: 170px" @keyup.enter="fetchLogs" @clear="fetchLogs" />
            <el-input v-model="logFilters.action" placeholder="动作类型（如 approve / review）" clearable style="width: 210px" @keyup.enter="fetchLogs" @clear="fetchLogs" />
            <el-input v-model="logFilters.keyword" placeholder="资源 / 详情关键字" clearable style="width: 220px" :prefix-icon="Search" @keyup.enter="fetchLogs" @clear="fetchLogs" />
            <el-button type="primary" round @click="fetchLogs">检索日志</el-button>
          </div>

          <el-table v-loading="loadingLogs" :data="auditLogs" style="width: 100%">
            <el-table-column label="操作时间" width="170">
              <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column prop="user_name" label="操作人" width="130">
              <template #default="{ row }">{{ row.user_name || row.operator_name || '系统' }}</template>
            </el-table-column>
            <el-table-column label="动作" width="170">
              <template #default="{ row }"><el-tag size="small" type="info" effect="plain" round>{{ actionLabel(row.action) }}</el-tag></template>
            </el-table-column>
            <el-table-column prop="resource" label="操作资源" min-width="180" show-overflow-tooltip>
              <template #default="{ row }">{{ row.resource || row.resource_type || '—' }} <span v-if="row.resource_id" class="text-muted">#{{ row.resource_id }}</span></template>
            </el-table-column>
            <el-table-column label="详情摘要" min-width="260" show-overflow-tooltip>
              <template #default="{ row }">{{ formatDetail(row.detail) }}</template>
            </el-table-column>
            <el-table-column prop="ip" label="来源 IP" width="140">
              <template #default="{ row }">{{ row.ip || '—' }}</template>
            </el-table-column>
            <template #empty><el-empty description="暂无符合条件的审计日志" /></template>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </div>

    <el-dialog v-model="verifyDialog" :title="verifyForm.decision === 'approve' ? '确认核验线下官方授权' : '撤销官方授权'" width="480px">
      <p class="text-muted fs-13 mt-0">志愿者：<strong>{{ currentVolunteer?.name || currentVolunteer?.user_name }}</strong></p>
      <el-input v-model="verifyForm.note" type="textarea" :rows="3" placeholder="核验说明 / 撤销原因" />
      <template #footer>
        <el-button @click="verifyDialog = false">取消</el-button>
        <el-button :type="verifyForm.decision === 'approve' ? 'success' : 'danger'" :loading="verifying" @click="submitVerify">确认</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh, Search, Lock } from '@element-plus/icons-vue'
import { http, toastError } from '../../api'
import StatusTag from '../../components/StatusTag.vue'
import { actionLabel, fmtNum, fmtTime, roleLabel } from '../../utils/format'

const router = useRouter()
const activeTab = ref('users')
const loadingUsers = ref(false)
const loadingLogs = ref(false)
const loadingVols = ref(false)
const users = ref<any[]>([])
const volunteers = ref<any[]>([])
const auditLogs = ref<any[]>([])

const allRoles = [
  { value: 'donor', label: '捐赠方 / 公众' },
  { value: 'demand', label: '需求方' },
  { value: 'reviewer', label: '审核批复员' },
  { value: 'warehouse', label: '仓储管理方' },
  { value: 'volunteer', label: '志愿者' },
  { value: 'admin', label: '平台管理员' },
]

const userFilters = reactive({ keyword: '', role: '' })
const logFilters = reactive({ user_name: '', action: '', keyword: '' })

function listOf(data: any): any[] {
  if (Array.isArray(data)) return data
  return data?.items || data?.list || data?.records || data?.rows || []
}

const roleStats = computed(() =>
  allRoles.map((r) => ({
    role: r.value,
    label: r.label,
    count: users.value.filter((u) => (u.roles || []).includes(r.value)).length,
  })),
)

function roleTagType(role: string) {
  const map: Record<string, any> = { admin: 'danger', warehouse: 'warning', reviewer: 'primary', demand: 'success', volunteer: 'info', donor: 'info' }
  return map[role] || 'info'
}

function formatDetail(detail: any) {
  if (detail === null || detail === undefined) return '—'
  if (typeof detail === 'string') return detail
  try {
    return JSON.stringify(detail)
  } catch {
    return String(detail)
  }
}

async function fetchUsers() {
  loadingUsers.value = true
  try {
    const params: Record<string, any> = {}
    if (userFilters.keyword) params.keyword = userFilters.keyword
    if (userFilters.role) params.role = userFilters.role
    const res = await http.get('/users', { params })
    users.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取用户列表失败')
  } finally {
    loadingUsers.value = false
  }
}

async function fetchVolunteers() {
  loadingVols.value = true
  try {
    const res = await http.get('/volunteers')
    volunteers.value = listOf(res.data)
  } catch (err) {
    volunteers.value = []
    toastError(err, '获取志愿者列表失败')
  } finally {
    loadingVols.value = false
  }
}

async function fetchLogs() {
  loadingLogs.value = true
  try {
    const params: Record<string, any> = {}
    if (logFilters.user_name) params.user_name = logFilters.user_name
    if (logFilters.action) params.action = logFilters.action
    if (logFilters.keyword) params.keyword = logFilters.keyword
    const res = await http.get('/audit-logs', { params })
    auditLogs.value = listOf(res.data)
  } catch (err) {
    toastError(err, '获取审计日志失败')
  } finally {
    loadingLogs.value = false
  }
}

const verifyDialog = ref(false)
const verifying = ref(false)
const currentVolunteer = ref<any>(null)
const verifyForm = reactive({ decision: 'approve', note: '' })

function openVerify(row: any, decision: string) {
  currentVolunteer.value = row
  verifyForm.decision = decision
  verifyForm.note = ''
  verifyDialog.value = true
}

async function submitVerify() {
  verifying.value = true
  try {
    await http.post(`/volunteers/${currentVolunteer.value.id}/verify-official`, {
      decision: verifyForm.decision,
      note: verifyForm.note,
    })
    ElMessage.success('操作成功，已写入审计日志')
    verifyDialog.value = false
    fetchVolunteers()
    fetchLogs()
  } catch (err) {
    toastError(err, '操作失败')
  } finally {
    verifying.value = false
  }
}

function loadAll() {
  fetchUsers()
  fetchVolunteers()
  fetchLogs()
}

onMounted(loadAll)
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.shrink-0 { flex-shrink: 0; }
.role-dist { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.role-box { padding: 12px 14px; border-radius: 14px; background: #f6faf9; border: 1px solid rgba(23, 107, 99, 0.1); display: flex; flex-direction: column; gap: 4px; }
.role-box span { font-size: 12px; color: #687b82; }
.role-box strong { font-size: 22px; color: #176b63; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.mt-0 { margin-top: 0; }
.m-0 { margin: 0; }
.mb-16 { margin-bottom: 16px; }
.mb-20 { margin-bottom: 20px; }
@media (max-width: 1100px) {
  .role-dist { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
</style>
