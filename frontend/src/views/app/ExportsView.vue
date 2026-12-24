<template>
  <div>
    <div class="page-head">
      <div>
        <h2>{{ isVolunteer ? '协作记录与公示报表导出' : '统计与报表导出中心' }}</h2>
        <p>按需导出结构化台账与公示报告，支持 Excel、CSV、PDF 三种格式与救援事件维度筛选。</p>
      </div>
    </div>

    <div v-if="isVolunteer" class="notice-strip warning mb-20">
      <el-icon color="#e9783d" size="20" class="shrink-0"><InfoFilled /></el-icon>
      <div>
        <strong>志愿者导出范围说明</strong>
        <p class="m-0 mt-4">您可导出志愿协作与工时台账、综合透明公示报告等公开及本人相关报表。涉及仓库内部成本或他人敏感信息的受限字段，系统会按当前登录身份自动脱敏或过滤。</p>
      </div>
    </div>

    <ExportPanel :compact="false" default-type="report" />

    <div class="panel mt-24">
      <h3 class="m-0 mb-12">数据口径与透明承诺说明</h3>
      <div class="grid-2 caliber-grid">
        <div class="caliber-item">
          <strong>1. 实物到位 ≠ 认领意向</strong>
          <p>报表中“已签收/已入库”仅统计已完成终端签收或仓库责任人过账确认的实物数量；认领未填单与在途发运作为独立过程指标列示，不虚增到位进度。</p>
        </div>
        <div class="caliber-item">
          <strong>2. 库存快照时效</strong>
          <p>库存台账导出为生成时刻的快照，包含预占与可用库存拆分。出入库流水以责任人过账时间为准，可追溯单笔调整前后余额。</p>
        </div>
        <div class="caliber-item">
          <strong>3. 权限内最小可见</strong>
          <p>平台严格按照当前登录角色导出可见数据：需求方导出本机构/可见需求，仓库方导出仓储相关台账，志愿者导出协作记录与公开报告。</p>
        </div>
        <div class="caliber-item">
          <strong>4. 格式选型建议</strong>
          <p>日常对账、批量筛选与公式核算优先使用 <strong>.xlsx</strong>；接入其他系统或脚本分析使用 <strong>.csv</strong>；对外公示、存档留痕使用 <strong>.pdf</strong>。</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { InfoFilled } from '@element-plus/icons-vue'
import ExportPanel from '../../components/ExportPanel.vue'
import { hasRole } from '../../auth'

const isVolunteer = computed(() => hasRole('volunteer'))
</script>

<style scoped>
.page-head { display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; margin-bottom: 22px; }
.page-head h2 { margin: 0 0 6px; font-size: 26px; letter-spacing: -0.03em; }
.page-head p { margin: 0; color: #687b82; }
.shrink-0 { flex-shrink: 0; }
.m-0 { margin: 0; }
.mt-4 { margin-top: 4px; }
.mb-12 { margin-bottom: 12px; }
.mb-20 { margin-bottom: 20px; }
.mt-24 { margin-top: 24px; }
.caliber-grid { row-gap: 18px; }
.caliber-item { padding: 16px 18px; background: #f7fafa; border-radius: 14px; border: 1px solid rgba(20, 42, 51, 0.06); }
.caliber-item strong { font-size: 14px; color: #176b63; }
.caliber-item p { margin: 8px 0 0; font-size: 13px; color: #5d7078; line-height: 1.7; }
</style>
