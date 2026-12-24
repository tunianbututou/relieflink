<template>
  <div>
    <div class="quick-export-row" :class="{ 'compact-row': compact }">
      <div class="quick-label">
        <strong>{{ actionParams ? '一键导出当前行动公示报表' : '一键导出公示报表' }}</strong>
        <span v-if="actionParams">已锁定当前看板视角：{{ actionScopeText }} · 侧重：{{ actionFocusText }}</span>
        <span v-else>选择格式直接下载当前选定类型：{{ currentTypeMeta.label }}</span>
      </div>
      <div class="flex flex-wrap gap-8">
        <el-button type="success" round :loading="downloading === 'xlsx'" @click="runExport('xlsx')"><el-icon class="mr-4"><Grid /></el-icon>导出 Excel</el-button>
        <el-button type="primary" round :loading="downloading === 'csv'" @click="runExport('csv')"><el-icon class="mr-4"><Document /></el-icon>导出 CSV</el-button>
        <el-button class="btn-orange" type="primary" round :loading="downloading === 'pdf'" @click="runExport('pdf')"><el-icon class="mr-4"><DocumentCopy /></el-icon>导出 PDF 报告</el-button>
      </div>
    </div>

    <div v-if="!compact" class="panel mt-20">
      <div class="flex-between mb-16">
        <h3 class="block-title">选择报表类型</h3>
        <el-select v-model="eventId" clearable placeholder="全部救援事件（可筛选）" style="width: 280px" @visible-change="onEventDropdown">
          <el-option v-for="e in events" :key="e.id" :label="e.title" :value="e.id" />
        </el-select>
      </div>
      <div class="report-grid">
        <button
          v-for="item in reportCards"
          :key="item.value"
          type="button"
          class="report-card"
          :class="{ active: selectedType === item.value }"
          @click="selectedType = item.value"
        >
          <span class="report-icon"><el-icon :size="21"><component :is="item.icon" /></el-icon></span>
          <span class="report-title">{{ item.label }}</span>
          <span class="report-desc">{{ item.desc }}</span>
          <el-icon v-if="selectedType === item.value" class="report-check" color="#176b63"><CircleCheckFilled /></el-icon>
        </button>
      </div>

      <h3 class="block-title mt-24 mb-12">格式差异与适用场景</h3>
      <div class="format-grid">
        <button type="button" class="format-card" :class="{ active: selectedFormat === 'xlsx' }" @click="selectedFormat = 'xlsx'">
          <div class="flex-between"><strong class="format-name excel">.xlsx Excel</strong><span class="pill pill-green">推荐业务核对</span></div>
          <p>支持单元格数字格式、筛选与自动换行，适合仓库盘点、财务核对和多字段台账二次分析。</p>
        </button>
        <button type="button" class="format-card" :class="{ active: selectedFormat === 'csv' }" @click="selectedFormat = 'csv'">
          <div class="flex-between"><strong class="format-name csv">.csv CSV</strong><span class="pill">轻量通用</span></div>
          <p>纯文本表格体积小、跨系统兼容性强，适合数据导入 BI、Python/Excel 分析；不包含多表样式与图表。</p>
        </button>
        <button type="button" class="format-card" :class="{ active: selectedFormat === 'pdf' }" @click="selectedFormat = 'pdf'">
          <div class="flex-between"><strong class="format-name pdf">.pdf PDF</strong><span class="pill pill-orange">正式归档公示</span></div>
          <p>版式固定、排版适合阅读和打印盖章，适合社会公示、汇报留档与跨设备无差异分发。</p>
        </button>
      </div>

      <div class="export-cta-bar mt-20">
        <div class="text-muted fs-13">
          将下载 <strong class="text-green">{{ currentTypeMeta.label }}</strong> ·
          <strong>{{ selectedFormat.toUpperCase() }}</strong>
          <span v-if="selectedEventTitle"> · {{ selectedEventTitle }}</span>
          <span v-else> · 全部事件汇总</span>
        </div>
        <el-button type="primary" size="large" :loading="Boolean(downloading)" @click="runExport(selectedFormat)">
          <el-icon class="mr-6"><Download /></el-icon>立即下载文件
        </el-button>
      </div>
    </div>

    <div v-if="!compact && exportHistory.length" class="panel mt-20">
      <div class="flex-between mb-12">
        <h3 class="block-title">最近导出记录</h3>
        <span class="text-muted fs-12">仅记录本机最近 20 次下载</span>
      </div>
      <el-table :data="exportHistory" size="small">
        <el-table-column prop="filename" label="文件名" min-width="280" show-overflow-tooltip />
        <el-table-column prop="typeLabel" label="报表类型" min-width="170" />
        <el-table-column label="格式" width="100">
          <template #default="{ row }"><span class="pill">{{ row.format.toUpperCase() }}</span></template>
        </el-table-column>
        <el-table-column label="导出时间" width="170">
          <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Box, DataAnalysis, Download, FirstAidKit, Histogram, Ticket, Van, Avatar } from '@element-plus/icons-vue'
import { downloadExport, exportHistory, exportTypeMeta, http, toastError } from '../api'
import { fmtTime } from '../utils/format'
import { authState } from '../auth'

const props = withDefaults(defineProps<{
  compact?: boolean
  defaultType?: string
  defaultEventId?: number | null
  actionParams?: { scope?: string; event_id?: number | null; category?: string; focus?: string } | null
}>(), { compact: false, defaultType: 'report', defaultEventId: null, actionParams: null })

const selectedType = ref(props.defaultType)
const selectedFormat = ref<'xlsx' | 'csv' | 'pdf'>('xlsx')
const eventId = ref<any>(props.defaultEventId ?? null)
watch(() => props.defaultEventId, (v) => { eventId.value = v ?? null })
watch(() => props.defaultType, (v) => { selectedType.value = v })
const events = ref<any[]>([])
const eventsLoaded = ref(false)
const downloading = ref('')

const iconMap: Record<string, any> = {
  FirstAidKit,
  Van,
  Box,
  Ticket,
  Histogram,
  DataAnalysis,
  Avatar,
}

const cardDefs = [
  { value: 'action_board', ...exportTypeMeta.action_board, icon: 'DataAnalysis' },
  { value: 'report', ...exportTypeMeta.report, icon: 'DataAnalysis' },
  { value: 'demands', ...exportTypeMeta.demands, icon: 'FirstAidKit' },
  { value: 'logistics', ...exportTypeMeta.logistics, icon: 'Van' },
  { value: 'inventory', ...exportTypeMeta.inventory, icon: 'Box' },
  { value: 'inbound', ...exportTypeMeta.inbound, icon: 'Ticket' },
  { value: 'outbound', ...exportTypeMeta.outbound, icon: 'Histogram' },
  { value: 'volunteers', ...exportTypeMeta.volunteers, icon: 'Avatar' },
]

const allowedReportTypes = computed(() => {
  const roles = authState.user?.roles || []
  if (roles.some((r) => ['admin', 'reviewer', 'warehouse', 'demand'].includes(r))) {
    return cardDefs.map((c) => c.value)
  }
  return ['action_board', 'report', 'demands']
})
const reportCards = computed(() => cardDefs.filter((c) => allowedReportTypes.value.includes(c.value)).map((c) => ({ ...c, icon: iconMap[c.icon] })))
const currentTypeMeta = computed(() => exportTypeMeta[selectedType.value] || { label: selectedType.value, desc: '' })
const selectedEventTitle = computed(() => events.value.find((e) => e.id === eventId.value)?.title || '')
const actionScopeText = computed(() => {
  const s = props.actionParams?.scope
  if (s === 'event') return '事件救援行动'
  if (s === 'category') return `专项物资：${props.actionParams?.category || ''}`
  if (s === 'focus') return '保障侧重专题'
  return '全平台统筹'
})
const actionFocusText = computed(() => props.actionParams?.focus || '默认侧重')

async function loadEvents() {
  if (eventsLoaded.value) return
  try {
    const res = await http.get('/events')
    events.value = Array.isArray(res.data) ? res.data : []
    eventsLoaded.value = true
  } catch {
    // 导出仍可不选事件使用
  }
}

function onEventDropdown(open: boolean) {
  if (open) loadEvents()
}

async function runExport(format: 'xlsx' | 'csv' | 'pdf') {
  if (downloading.value) return
  downloading.value = format
  try {
    const rawType = props.compact ? props.defaultType : selectedType.value
    const type = allowedReportTypes.value.includes(rawType) ? rawType : 'action_board'
    if (type === 'action_board' && props.actionParams) {
      const filename = await downloadExport({
        type, format,
        event_id: props.actionParams.event_id ?? undefined,
        scope: props.actionParams.scope,
        category: props.actionParams.category,
        focus: props.actionParams.focus,
      })
      ElMessage.success(`已开始下载：${filename}`)
      return
    }
    const filename = await downloadExport({ type, format, event_id: eventId.value })
    ElMessage.success(`已开始下载：${filename}`)
  } catch (err) {
    toastError(err, '导出失败，请确认权限或稍后重试')
  } finally {
    downloading.value = ''
  }
}

onMounted(loadEvents)
</script>

<style scoped>
.quick-export-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 16px;
  padding: 20px 24px;
  border-radius: 20px;
  background: linear-gradient(135deg, #123c3a, #176b63);
  color: #fff;
  box-shadow: 0 16px 34px -18px rgba(18, 60, 58, 0.5);
}
.quick-label {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.quick-label strong {
  font-size: 16px;
}
.quick-label span {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.72);
}
.mr-4 { margin-right: 4px; }
.mr-6 { margin-right: 6px; }
.fs-12 { font-size: 12px; }
.fs-13 { font-size: 13px; }
.block-title {
  margin: 0;
  font-size: 17px;
  font-weight: 800;
  color: #142a33;
}
.report-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
.report-card {
  position: relative;
  text-align: left;
  padding: 18px;
  border-radius: 16px;
  border: 1px solid rgba(20, 42, 51, 0.09);
  background: #fbfdfd;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition: all 0.2s ease;
}
.report-card:hover {
  border-color: rgba(23, 107, 99, 0.35);
}
.report-card.active {
  background: #eff8f5;
  border-color: #176b63;
  box-shadow: 0 0 0 3px rgba(23, 107, 99, 0.08);
}
.report-icon {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: #eaf5f3;
  color: #176b63;
  display: flex;
  align-items: center;
  justify-content: center;
}
.report-title {
  font-weight: 800;
  color: #142a33;
}
.report-desc {
  font-size: 12px;
  color: #687b82;
  line-height: 1.5;
}
.report-check {
  position: absolute;
  top: 16px;
  right: 16px;
}
.format-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}
.format-card {
  text-align: left;
  padding: 18px;
  border-radius: 16px;
  border: 1px solid rgba(20, 42, 51, 0.1);
  background: #fff;
  cursor: pointer;
}
.format-card.active {
  border-color: #176b63;
  background: #f6fcfa;
  box-shadow: 0 0 0 3px rgba(23, 107, 99, 0.07);
}
.format-name {
  font-size: 16px;
}
.format-name.excel { color: #23785b; }
.format-name.csv { color: #2d6da3; }
.format-name.pdf { color: #d9622b; }
.format-card p {
  margin: 10px 0 0;
  font-size: 12.5px;
  color: #5f737a;
  line-height: 1.65;
}
.export-cta-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
  padding: 16px 20px;
  border-radius: 16px;
  background: #f3f7f6;
}
@media (max-width: 1100px) {
  .report-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 768px) {
  .report-grid, .format-grid { grid-template-columns: 1fr; }
}
</style>
