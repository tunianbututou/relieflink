<template>
  <div v-if="shipment" class="shipment-box">
    <div class="route-card">
      <div class="route-end">
        <span class="route-label">始发</span>
        <strong>{{ shipment.origin || '捐赠地' }}</strong>
      </div>
      <div class="route-line">
        <span class="route-progress" :style="{ width: routePercent + '%' }"></span>
        <span class="truck-dot" :style="{ left: `calc(${routePercent}% - 15px)` }">
          <el-icon><Van /></el-icon>
        </span>
      </div>
      <div class="route-end right">
        <span class="route-label">收货 / 目的地</span>
        <strong>{{ shipment.destination || shipment.demand_title || '救灾点' }}</strong>
      </div>
    </div>

    <div class="shipment-meta-grid">
      <div><span>运单状态</span><StatusTag :status="shipment.status" kind="shipment" /></div>
      <div><span>承运商</span><strong>{{ shipment.carrier || '—' }}</strong></div>
      <div><span>当前位置</span><strong>{{ shipment.current_location || '待揽收更新' }}</strong></div>
      <div><span>预计到达</span><strong>{{ shipment.eta ? fmtTime(shipment.eta) : '—' }}</strong></div>
      <div><span>发运数量</span><strong class="num">{{ fmtNum(shipment.total_qty) }}</strong></div>
      <div><span>已签收 / 入库</span><strong class="num">{{ fmtNum(shipment.received_qty || shipment.inbound_qty) }}</strong></div>
    </div>

    <el-alert v-if="shipment.has_exception" type="error" :closable="false" show-icon class="mb-16" title="该运单存在物流异常，请查看下方异常节点与处置进度" />

    <div v-if="shipment.items?.length" class="shipment-items">
      <span v-for="(it, idx) in shipment.items" :key="idx" class="pill">{{ it.item_name }} × {{ fmtNum(it.qty) }}{{ it.unit || '' }}</span>
    </div>

    <el-divider content-position="left">物流轨迹</el-divider>
    <el-empty v-if="!sortedNodes.length" description="暂无轨迹节点，运单号刚提交或待揽收" :image-size="72" />
    <el-timeline v-else class="track-timeline">
      <el-timeline-item
        v-for="(node, idx) in sortedNodes"
        :key="idx"
        :type="nodeTypeColor(node.node_type, idx)"
        :hollow="idx !== 0"
        :timestamp="fmtTime(node.time) + (node.location ? ` · ${node.location}` : '')"
        placement="top"
      >
        <div class="node-card" :class="{ latest: idx === 0 }">
          <div class="flex-between">
            <strong>{{ node.title || nodeTypeLabel(node.node_type) }}</strong>
            <span class="pill" :class="{ 'pill-green': node.node_type === 'signed', 'pill-orange': node.node_type === 'exception' }">
              {{ nodeTypeLabel(node.node_type) }}
            </span>
          </div>
          <p v-if="node.description">{{ node.description }}</p>
          <el-image
            v-if="node.photo"
            :src="node.photo"
            :preview-src-list="[node.photo]"
            fit="cover"
            class="node-photo"
            preview-teleported
          />
        </div>
      </el-timeline-item>
    </el-timeline>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import StatusTag from './StatusTag.vue'
import { fmtNum, fmtTime, nodeTypeLabel } from '../utils/format'

const props = defineProps<{ shipment: any }>()

const sortedNodes = computed(() => {
  const nodes = [...(props.shipment?.nodes || [])]
  return nodes.sort((a, b) => new Date(String(b.time).replace(' ', 'T')).getTime() - new Date(String(a.time).replace(' ', 'T')).getTime())
})

const routePercent = computed(() => {
  if (props.shipment?.status === 'SIGNED') return 100
  if (!sortedNodes.value.length) return 8
  const t = props.shipment?.status
  if (t === 'ARRIVED') return 88
  if (t === 'EXCEPTION' || t === 'RETURNING') return 45
  return Math.min(92, Math.max(18, sortedNodes.value.length * 18))
})

function nodeTypeColor(type: string, idx: number) {
  if (type === 'exception') return 'danger'
  if (type === 'signed') return 'success'
  if (type === 'arrived' || type === 'delivering') return 'warning'
  return idx === 0 ? 'primary' : 'info'
}
</script>

<style scoped>
.shipment-box {
  display: flex;
  flex-direction: column;
}
.route-card {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 18px 20px;
  border-radius: 16px;
  background: linear-gradient(135deg, #eef7f4, #f9f8f4);
  border: 1px solid rgba(23, 107, 99, 0.12);
  margin-bottom: 16px;
}
.route-end {
  width: 180px;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}
.route-end.right {
  text-align: right;
}
.route-label {
  font-size: 12px;
  color: #687b82;
  margin-bottom: 4px;
}
.route-end strong {
  font-size: 15px;
  color: #142a33;
}
.route-line {
  flex: 1;
  height: 4px;
  border-radius: 99px;
  background: #d8e4e2;
  position: relative;
}
.route-progress {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #176b63, #e9783d);
}
.truck-dot {
  position: absolute;
  top: -14px;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #fff;
  color: #176b63;
  border: 2px solid #176b63;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 10px rgba(20, 42, 51, 0.14);
}
.shipment-meta-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px 20px;
  padding: 16px;
  border-radius: 14px;
  background: #f8fafa;
  margin-bottom: 14px;
}
.shipment-meta-grid > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.shipment-meta-grid span {
  font-size: 12px;
  color: #7a8b91;
}
.shipment-meta-grid strong {
  font-size: 13px;
  color: #142a33;
}
.shipment-items {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}
.node-card {
  padding: 14px 16px;
  background: #fff;
  border-radius: 14px;
  border: 1px solid rgba(20, 42, 51, 0.08);
}
.node-card.latest {
  border-color: rgba(23, 107, 99, 0.32);
  background: #f7fcfa;
}
.node-card p {
  margin: 8px 0 0;
  font-size: 13px;
  color: #586c73;
}
.node-photo {
  width: 150px;
  height: 100px;
  border-radius: 10px;
  margin-top: 10px;
}
@media (max-width: 600px) {
  .shipment-meta-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .route-end {
    width: auto;
    min-width: 80px;
  }
}
</style>
