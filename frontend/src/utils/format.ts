export type TagType = 'success' | 'warning' | 'info' | 'danger' | 'primary'

interface StatusMeta {
  label: string
  type: TagType
}

const demandStatusMap: Record<string, StatusMeta> = {
  DRAFT: { label: '草稿', type: 'info' },
  PENDING_REVIEW: { label: '待初审', type: 'warning' },
  RETURNED: { label: '退回补正', type: 'danger' },
  REJECTED: { label: '已驳回', type: 'danger' },
  PENDING_APPROVAL: { label: '待批复', type: 'warning' },
  PUBLISHED: { label: '募集/履约中', type: 'success' },
  PAUSED: { label: '已暂停', type: 'info' },
  DELISTED: { label: '已下架', type: 'info' },
  COMPLETED: { label: '已完成', type: 'success' },
  CLOSED: { label: '已关闭', type: 'info' },
}

const claimStatusMap: Record<string, StatusMeta> = {
  PENDING_SHIPMENT: { label: '待发货 · 待填运单', type: 'warning' },
  SHIPPED: { label: '已填运单 · 待揽收/在途', type: 'primary' },
  RECEIVED: { label: '已到货签收', type: 'success' },
  EXPIRED: { label: '超时释放', type: 'info' },
  CANCELLED: { label: '已取消', type: 'info' },
}

const shipmentStatusMap: Record<string, StatusMeta> = {
  WAYBILL_FILLED: { label: '已填运单 · 待揽收', type: 'warning' },
  IN_TRANSIT: { label: '运输中', type: 'primary' },
  ARRIVED: { label: '已到集散点', type: 'warning' },
  SIGNED: { label: '已签收', type: 'success' },
  EXCEPTION: { label: '异常中', type: 'danger' },
  RETURNING: { label: '退运中', type: 'info' },
}

const urgencyMap: Record<string, StatusMeta> = {
  CRITICAL: { label: '特急', type: 'danger' },
  URGENT: { label: '紧急', type: 'danger' },
  SEVERE: { label: '特急', type: 'danger' },
  HIGH: { label: '紧急', type: 'danger' },
  MEDIUM: { label: '较急', type: 'warning' },
  NORMAL: { label: '常规', type: 'info' },
  LOW: { label: '常规', type: 'info' },
  特急: { label: '特急', type: 'danger' },
  紧急: { label: '紧急', type: 'danger' },
  较急: { label: '较急', type: 'warning' },
  常规: { label: '常规', type: 'info' },
}

const genericMaps: Record<string, Record<string, StatusMeta>> = {
  inbound: {
    PENDING_CONFIRM: { label: '待责任人确认', type: 'warning' },
    CONFIRMED: { label: '已入库', type: 'success' },
    CANCELLED: { label: '已取消', type: 'info' },
  },
  outbound: {
    PENDING_CONFIRM: { label: '已预占 · 待确认', type: 'warning' },
    SHIPPED: { label: '已出库在途', type: 'primary' },
    SIGNED: { label: '已送达签收', type: 'success' },
    CANCELLED: { label: '已取消', type: 'info' },
  },
  quality: {
    QUALIFIED: { label: '合格', type: 'success' },
    PENDING: { label: '待检', type: 'warning' },
    FROZEN: { label: '冻结', type: 'info' },
    DAMAGED: { label: '残损', type: 'danger' },
  },
  official: {
    PENDING_OFFICIAL: { label: '待核验线下授权', type: 'warning' },
    VERIFIED: { label: '官方线下授权已核验', type: 'success' },
    REVOKED: { label: '已撤销', type: 'danger' },
  },
  effective: {
    ACTIVE: { label: '生效中', type: 'success' },
    PENDING: { label: '待审批', type: 'warning' },
    INACTIVE: { label: '未生效', type: 'info' },
  },
  approval: {
    APPROVED: { label: '已通过', type: 'success' },
    REJECTED: { label: '已拒绝', type: 'danger' },
    PENDING: { label: '待审批', type: 'warning' },
    NONE: { label: '未申请', type: 'info' },
    REVOKED: { label: '已撤销', type: 'info' },
  },
  claimEvent: {
    PENDING: { label: '待确认', type: 'warning' },
    APPROVED: { label: '已确认', type: 'success' },
    PARTIAL: { label: '部分确认', type: 'warning' },
    REJECTED: { label: '已拒绝', type: 'danger' },
  },
}

const roleMap: Record<string, string> = {
  donor: '捐赠方 / 公众',
  demand: '需求方',
  reviewer: '审核批复员',
  warehouse: '仓储管理方',
  volunteer: '志愿者',
  admin: '平台管理员',
}

const nodeTypeMap: Record<string, string> = {
  claim: '认领意向',
  waybill: '填写运单',
  transit: '运输中转',
  arrived: '到达集散',
  delivering: '派送中',
  signed: '签收',
  exception: '物流异常',
}

const actionMap: Record<string, string> = {
  submit: '提交审核',
  owner_confirm: '归属方确认',
  review_pass: '初审通过',
  review_return: '初审退回',
  review_reject: '初审驳回',
  approve: '批复上架',
  pause: '暂停募集',
  resume: '恢复募集',
  delist: '下架需求',
  close: '关闭需求',
  request_change: '申请变更',
  approve_change: '批准变更',
  create: '创建需求',
}

export function statusMeta(status: string, kind = 'demand'): StatusMeta {
  let map: Record<string, StatusMeta> = demandStatusMap
  if (kind === 'claim') map = claimStatusMap
  else if (kind === 'shipment') map = shipmentStatusMap
  else if (kind === 'urgency') map = urgencyMap
  else if (genericMaps[kind]) map = genericMaps[kind]
  if (map[status]) return map[status]
  if (urgencyMap[status] && kind === 'urgency') return urgencyMap[status]
  return { label: status || '—', type: 'info' }
}

export function statusLabel(status: string, kind = 'demand') {
  return statusMeta(status, kind).label
}

export function roleLabel(role: string) {
  return roleMap[role] || role || '公众用户'
}

export function nodeTypeLabel(type: string) {
  return nodeTypeMap[type] || type || '物流节点'
}

export function actionLabel(action: string) {
  return actionMap[action] || action || '状态变更'
}

export function deliveryModeLabel(mode: string) {
  return mode === 'DIRECT' ? '直送需求现场' : mode === 'WAREHOUSE' ? '发往救灾仓库' : mode || '按需求方指引'
}

export function costBearerLabel(value: string) {
  const map: Record<string, string> = {
    DONOR: '捐赠方承担',
    RECEIVER: '需求方承担',
    PLATFORM: '公益基金 / 平台协调承担',
    NEGOTIABLE: '双方协商承担',
    捐赠方: '捐赠方承担',
    需求方: '需求方承担',
    协商: '双方协商承担',
  }
  return map[value] || value || '双方协商'
}

export function fmtNum(value: any) {
  const n = Number(value)
  if (value === null || value === undefined || value === '' || Number.isNaN(n)) return '0'
  return n.toLocaleString('zh-CN', { maximumFractionDigits: 1 })
}

export function fmtRate(value: any) {
  const n = Number(value || 0)
  if (Number.isNaN(n)) return '0%'
  return `${n.toFixed(1).replace(/\.0$/, '')}%`
}

export function rateBar(value: any) {
  return Math.min(100, Math.max(0, Number(value || 0)))
}

export function fmtTime(value: any, withTime = true) {
  if (!value) return '—'
  const d = new Date(String(value).replace(' ', 'T'))
  if (Number.isNaN(d.getTime())) return String(value).slice(0, 16)
  const pad = (n: number) => String(n).padStart(2, '0')
  const date = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
  return withTime ? `${date} ${pad(d.getHours())}:${pad(d.getMinutes())}` : date
}

export function remainText(deadline: any) {
  if (!deadline) return '长期有效'
  const ms = new Date(String(deadline).replace(' ', 'T')).getTime() - Date.now()
  if (Number.isNaN(ms)) return String(deadline)
  if (ms <= 0) return '已截止'
  const hours = Math.floor(ms / 3600000)
  const days = Math.floor(hours / 24)
  if (days >= 1) return `剩 ${days} 天 ${hours % 24} 小时`
  if (hours >= 1) return `剩 ${hours} 小时`
  return `剩 ${Math.max(1, Math.floor(ms / 60000))} 分钟`
}

export function countdownInfo(expiresAt: any, remainingHours?: number) {
  let ms = NaN
  if (expiresAt) ms = new Date(String(expiresAt).replace(' ', 'T')).getTime() - Date.now()
  if (Number.isNaN(ms) && remainingHours !== undefined && remainingHours !== null) {
    ms = Number(remainingHours) * 3600000
  }
  if (Number.isNaN(ms)) return { expired: false, urgent: false, text: '待确认时限', hours: 0 }
  if (ms <= 0) return { expired: true, urgent: true, text: '已超时', hours: 0 }
  const totalMinutes = Math.floor(ms / 60000)
  const h = Math.floor(totalMinutes / 60)
  const m = totalMinutes % 60
  const hours = ms / 3600000
  const text = h >= 24 ? `${Math.floor(h / 24)} 天 ${h % 24} 小时` : `${h} 小时 ${String(m).padStart(2, '0')} 分`
  return { expired: false, urgent: hours < 4, text, hours }
}

export function optionValue(opt: any) {
  return typeof opt === 'object' && opt !== null ? opt.value ?? opt.code ?? opt.id : opt
}

export function optionLabel(opt: any) {
  return typeof opt === 'object' && opt !== null ? opt.label ?? opt.name ?? String(opt.value ?? '') : String(opt ?? '')
}
