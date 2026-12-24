<template>
  <div>
    <PublicHeader />
    <section class="page-hero">
      <div class="page-container">
        <div class="flex-between flex-wrap gap-20">
          <div>
            <div class="section-eyebrow">Demand Marketplace</div>
            <h1>需求大厅</h1>
            <p>每一项缺口都来自已核验机构或经确认的现场需求。认领只表达意向，签收才计入实物到位。</p>
          </div>
          <div class="hall-summary">
            <div><span>当前结果</span><strong class="num">{{ filteredList.length }}</strong><small>项需求</small></div>
            <div><span>剩余实物缺口</span><strong class="num">{{ fmtNum(totalGap) }}</strong><small>件/单位</small></div>
          </div>
        </div>
      </div>
    </section>

    <div class="page-container hall-body">
      <div class="filter-bar">
        <el-input v-model="filters.keyword" clearable placeholder="搜索物资、机构、需求标题" style="width: 250px" :prefix-icon="Search" @keyup.enter="fetchList" @clear="fetchList" />
        <el-select v-model="filters.event_id" clearable filterable placeholder="所属救援事件" style="width: 210px" @change="fetchList">
          <el-option v-for="e in events" :key="e.id" :label="e.title" :value="e.id" />
        </el-select>
        <el-select v-model="filters.category" clearable placeholder="物资品类" style="width: 150px" @change="fetchList">
          <el-option v-for="c in categoryOptions" :key="c.value" :label="c.label" :value="c.value" />
        </el-select>
        <el-select v-model="filters.urgency" clearable placeholder="紧急程度" style="width: 128px" @change="fetchList">
          <el-option v-for="u in urgencyOptions" :key="u.value" :label="u.label" :value="u.value" />
        </el-select>
        <el-select v-model="filters.status" placeholder="需求状态" style="width: 150px" @change="fetchList">
          <el-option label="募集 / 履约中" value="PUBLISHED" />
          <el-option label="全部公开状态" value="PUBLIC" />
          <el-option label="已暂停" value="PAUSED" />
          <el-option label="已完成" value="COMPLETED" />
        </el-select>
        <el-button type="primary" @click="fetchList">筛选</el-button>
        <el-button link @click="resetFilters">重置</el-button>
      </div>

      <div class="list-toolbar">
        <div class="sort-tabs">
          <span class="text-muted fs-13 mr-8">排序：</span>
          <button v-for="s in sortOptions" :key="s.value" :class="{ active: sortBy === s.value }" @click="sortBy = s.value">{{ s.label }}</button>
        </div>
        <el-checkbox v-model="onlyGap">仅看仍有实物缺口</el-checkbox>
      </div>

      <div v-if="loadError" class="panel error-box">
        <el-result icon="warning" title="需求列表加载失败" sub-title="请确认后端服务已启动，稍后重试">
          <template #extra><el-button type="primary" @click="fetchList">重新加载</el-button></template>
        </el-result>
      </div>
      <div v-else v-loading="loading" class="cards-grid">
        <DemandCard v-for="item in pagedList" :key="item.id" :demand="item" @changed="fetchList" />
      </div>

      <el-empty v-if="!loading && !loadError && !filteredList.length" description="没有符合条件的物资需求，试试放宽筛选条件">
        <el-button type="primary" plain @click="resetFilters">清空筛选条件</el-button>
      </el-empty>

      <div v-if="filteredList.length > pageSize" class="flex-center mt-24">
        <el-pagination v-model:current-page="page" layout="prev, pager, next, total" :total="filteredList.length" :page-size="pageSize" background />
      </div>
    </div>
    <PublicFooter />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { http, loadMeta, metaState } from '../api'
import { fmtNum, optionLabel, optionValue, statusLabel } from '../utils/format'
import PublicHeader from '../components/PublicHeader.vue'
import PublicFooter from '../components/PublicFooter.vue'
import DemandCard from '../components/DemandCard.vue'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const loadError = ref(false)
const list = ref<any[]>([])
const events = ref<any[]>([])
const sortBy = ref('urgent')
const onlyGap = ref(false)
const page = ref(1)
const pageSize = 12

const filters = reactive({
  keyword: '',
  event_id: route.query.event_id ? Number(route.query.event_id) || route.query.event_id : null as any,
  category: '',
  urgency: '',
  status: 'PUBLISHED',
})

const categoryOptions = computed(() => (metaState.categories || []).map((o: any) => ({ value: optionValue(o), label: optionLabel(o) })))
const urgencyOptions = computed(() => {
  const opts = (metaState.urgencies || []).map((o: any) => ({ value: optionValue(o), label: optionLabel(o) }))
  return opts.length ? opts : [{ value: 'URGENT', label: '紧急' }, { value: 'MEDIUM', label: '较急' }, { value: 'NORMAL', label: '常规' }]
})
const sortOptions = [
  { label: '最紧急', value: 'urgent' },
  { label: '缺口最大', value: 'gap' },
  { label: '即将截止', value: 'deadline' },
  { label: '最新发布', value: 'latest' },
]

const filteredList = computed(() => {
  let arr = [...list.value]
  if (filters.status === 'PUBLIC') arr = arr.filter((d) => ['PUBLISHED', 'PAUSED', 'COMPLETED'].includes(d.status))
  if (onlyGap.value) arr = arr.filter((d) => Number(d.stats?.remaining_gap_qty ?? 1) > 0)
  const urgencyWeight = (u: string) => ({ CRITICAL: 5, SEVERE: 5, URGENT: 4, HIGH: 4, MEDIUM: 3, NORMAL: 2, LOW: 1 } as any)[u] || 3
  arr.sort((a, b) => {
    if (sortBy.value === 'urgent') return urgencyWeight(b.urgency) - urgencyWeight(a.urgency) || Number(b.stats?.remaining_gap_qty || 0) - Number(a.stats?.remaining_gap_qty || 0)
    if (sortBy.value === 'gap') return Number(b.stats?.remaining_gap_qty || 0) - Number(a.stats?.remaining_gap_qty || 0)
    if (sortBy.value === 'deadline') return new Date(a.deadline || '2099-01-01').getTime() - new Date(b.deadline || '2099-01-01').getTime()
    return new Date(b.created_at || 0).getTime() - new Date(a.created_at || 0).getTime()
  })
  return arr
})

const pagedList = computed(() => filteredList.value.slice((page.value - 1) * pageSize, page.value * pageSize))
const totalGap = computed(() => filteredList.value.reduce((sum, d) => sum + Number(d.stats?.remaining_gap_qty || 0), 0))

async function fetchList() {
  loading.value = true
  loadError.value = false
  try {
    const statusParam = filters.status === 'PUBLIC' ? '' : filters.status
    const params: any = { keyword: filters.keyword || undefined, category: filters.category || undefined, urgency: filters.urgency || undefined, status: statusParam || undefined, sort: sortBy.value }
    if (filters.event_id) params.event_id = filters.event_id
    const res = await http.get('/demands', { params })
    list.value = Array.isArray(res.data) ? res.data : []
    page.value = 1
  } catch {
    loadError.value = true
    list.value = []
  } finally {
    loading.value = false
  }
}

function resetFilters() {
  Object.assign(filters, { keyword: '', event_id: null, category: '', urgency: '', status: 'PUBLISHED' })
  onlyGap.value = false
  router.replace({ path: '/demands' })
  fetchList()
}

watch(() => route.query.event_id, (val) => {
  filters.event_id = val ? Number(val) || val : null
  fetchList()
})

onMounted(() => {
  loadMeta().catch(() => undefined)
  http.get('/events').then((res) => (events.value = res.data || [])).catch(() => undefined)
  fetchList()
})
void statusLabel
</script>

<style scoped>
.hall-summary {
  display: flex;
  gap: 28px;
  padding: 16px 24px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid var(--line);
  box-shadow: var(--shadow-sm);
}
.hall-summary > div {
  display: flex;
  flex-direction: column;
}
.hall-summary span { font-size: 12px; color: var(--muted); }
.hall-summary strong { font-size: 30px; line-height: 1.2; color: var(--green-900); }
.hall-summary small { font-size: 11px; color: var(--muted); }
.hall-body {
  padding: 28px 0 20px;
}
.list-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin: 22px 0 18px;
}
.sort-tabs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.sort-tabs button {
  border: 1px solid transparent;
  background: transparent;
  padding: 6px 13px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 600;
  color: #53686f;
  cursor: pointer;
}
.sort-tabs button.active {
  background: #eaf5f3;
  color: #176b63;
  border-color: rgba(23, 107, 99, 0.2);
}
.fs-13 { font-size: 13px; }
.mr-8 { margin-right: 8px; }
.cards-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
  min-height: 260px;
}
.error-box {
  padding: 10px;
}
@media (max-width: 1080px) {
  .cards-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 680px) {
  .cards-grid { grid-template-columns: 1fr; }
  .hall-summary { padding: 12px 16px; gap: 20px; }
  .hall-summary strong { font-size: 23px; }
}
</style>
