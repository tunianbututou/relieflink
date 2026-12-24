<template>
  <el-popover placement="bottom-end" :width="380" trigger="click" @show="fetchList">
    <template #reference>
      <el-badge :value="unreadCount" :hidden="unreadCount === 0" :max="99" class="bell-badge">
        <el-button circle aria-label="消息通知" class="bell-btn">
          <el-icon :size="18"><Bell /></el-icon>
        </el-button>
      </el-badge>
    </template>
    <div class="notice-pop">
      <div class="flex-between mb-12">
        <strong>消息与提醒</strong>
        <el-button link type="primary" size="small" :disabled="!unreadCount" @click="markRead">全部标为已读</el-button>
      </div>
      <div v-if="loading" class="py-24 text-center text-muted"><el-icon class="is-loading"><Loading /></el-icon> 加载中…</div>
      <el-empty v-else-if="!list.length" description="暂无新消息" :image-size="64" />
      <div v-else class="notice-list">
        <div v-for="item in list.slice(0, 10)" :key="item.id" class="notice-item" :class="{ unread: !item.is_read }" @click="showDetail(item)">
          <span class="dot" :class="{ read: item.is_read }"></span>
          <div class="flex-1 min-w-0">
            <div class="notice-title">{{ item.title }}</div>
            <div class="notice-content">{{ item.content }}</div>
            <div class="notice-time">{{ fmtTime(item.created_at) }}</div>
          </div>
        </div>
      </div>
    </div>
  </el-popover>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessageBox } from 'element-plus'
import { http, toastError } from '../api'
import { authState } from '../auth'
import { fmtTime } from '../utils/format'

const list = ref<any[]>([])
const loading = ref(false)
let timer: any = null

const unreadCount = computed(() => list.value.filter((i) => !i.is_read).length)

async function fetchList() {
  if (!authState.token) return
  loading.value = true
  try {
    const res = await http.get('/notifications')
    list.value = Array.isArray(res.data) ? res.data : []
  } catch (err) {
    // Silent on background polling; manual retry happens on popover open
    list.value = []
  } finally {
    loading.value = false
  }
}

async function markRead() {
  try {
    await http.post('/notifications/read', {})
    list.value.forEach((i) => (i.is_read = true))
  } catch (err) {
    toastError(err, '标记已读失败')
  }
}

function showDetail(item: any) {
  ElMessageBox.alert(item.content || '无详细内容', item.title || '消息详情', { confirmButtonText: '知道了' }).catch(() => undefined)
}

onMounted(() => {
  fetchList()
  timer = setInterval(fetchList, 45000)
})

onBeforeUnmount(() => clearInterval(timer))
</script>

<style scoped>
.bell-btn {
  border-color: transparent !important;
  background: rgba(20, 42, 51, 0.04) !important;
}
.notice-list {
  max-height: 390px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.notice-item {
  display: flex;
  gap: 10px;
  padding: 10px;
  border-radius: 10px;
  cursor: pointer;
}
.notice-item:hover {
  background: #f4f8f7;
}
.notice-item.unread {
  background: #eff8f5;
}
.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #e9783d;
  margin-top: 7px;
  flex-shrink: 0;
}
.dot.read {
  background: #d5dedf;
}
.notice-title {
  font-weight: 700;
  font-size: 13px;
  color: #142a33;
}
.notice-content {
  font-size: 12px;
  color: #4f646c;
  margin-top: 3px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.notice-time {
  font-size: 11px;
  color: #8a989d;
  margin-top: 4px;
}
.flex-1 { flex: 1; }
.min-w-0 { min-width: 0; }
.py-24 { padding: 24px 0; }
.text-center { text-align: center; }
</style>
