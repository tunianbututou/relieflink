import axios, { AxiosError } from 'axios'
import { ElMessage } from 'element-plus'
import { reactive } from 'vue'

export const http = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('rl_token')
  if (token) {
    config.headers = (config.headers || {}) as any
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const status = error.response?.status
    const url = String(error.config?.url || '')
    const isAuthEndpoint = ['/auth/login', '/auth/demo', '/auth/register'].some((p) => url.includes(p))
    if (status === 401 && !isAuthEndpoint) {
      const hadToken = Boolean(localStorage.getItem('rl_token'))
      localStorage.removeItem('rl_token')
      localStorage.removeItem('rl_user')
      window.dispatchEvent(new Event('auth:unauthorized'))
      if (hadToken && !window.location.pathname.startsWith('/login')) {
        const redirect = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.href = `/login?expired=1&redirect=${redirect}`
      }
    }
    return Promise.reject(error)
  },
)

export function extractDetail(data: any): string | null {
  if (!data) return null
  const detail = data.detail ?? data.message
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d) => (typeof d === 'string' ? d : d?.msg || JSON.stringify(d))).join('；')
  }
  return null
}

export async function getErrorMessage(error: any, fallback = '操作未完成，请稍后重试') {
  const data = error?.response?.data
  if (data instanceof Blob) {
    try {
      const text = await data.text()
      const parsed = JSON.parse(text)
      const msg = extractDetail(parsed)
      if (msg) return msg
    } catch {
      // ignore non-JSON blob errors
    }
  }
  const detail = extractDetail(data)
  if (detail) return detail
  if (error?.code === 'ECONNABORTED') return '请求超时，请检查网络后重试'
  if (!error?.response) return '暂时无法连接服务，请稍后重试'
  const status = error.response.status
  if (status === 403) return fallback || '当前身份无权执行此操作'
  if (status === 404) return fallback || '未找到对应记录'
  return `${fallback}（${status}）`
}

export async function toastError(error: any, fallback?: string) {
  ElMessage.error(await getErrorMessage(error, fallback))
}

export interface MetaData {
  categories: any[]
  units: any[]
  urgencies: any[]
  roles: any[]
  cost_bearers: any[]
  role_packages: any[]
  export_types: any[]
  [key: string]: any
}

export const metaState = reactive<MetaData>({
  categories: [],
  units: [],
  urgencies: [],
  roles: [],
  cost_bearers: [],
  role_packages: [],
  export_types: [],
})

let metaPromise: Promise<MetaData> | null = null
export function loadMeta(force = false) {
  if (metaPromise && !force) return metaPromise
  metaPromise = http
    .get('/meta')
    .then((res) => {
      Object.assign(metaState, res.data || {})
      return metaState
    })
    .catch((err) => {
      metaPromise = null
      throw err
    })
  return metaPromise
}

export const exportHistory = reactive<any[]>(
  (() => {
    try {
      return JSON.parse(localStorage.getItem('rl_export_history') || '[]')
    } catch {
      return []
    }
  })(),
)

export const exportTypeMeta: Record<string, { label: string; desc: string }> = {
  demands: { label: '物资需求与缺口台账', desc: '含申请、批复、认领、在途、签收及剩余缺口明细' },
  logistics: { label: '物流运单与轨迹报表', desc: '运单状态、承运商、节点、签收及异常汇总' },
  inventory: { label: '仓库库存台账', desc: '批次、效期、可用、预占与指定用途库存快照' },
  inbound: { label: '入库单据汇总', desc: '到货预报、清点草稿与责任人确认记录' },
  outbound: { label: '出库调拨汇总', desc: '库存预占、出库发运与终端签收记录' },
  report: { label: '综合透明公示报告', desc: '关键履约指标、趋势、漏斗与预警的综合报告' },
  volunteers: { label: '志愿协作与工时台账', desc: '授权状态、岗位包、有效期与确认工时记录' },
  action_board: { label: '当前行动视角公示报告', desc: '按行动范围、物资分类与侧重指标生成 KPI 与排行报告' },
}

export async function downloadExport(params: {
  type: string
  format: 'xlsx' | 'csv' | 'pdf'
  event_id?: string | number | null
  scope?: string
  category?: string
  focus?: string
}) {
  const query: Record<string, any> = { type: params.type, format: params.format }
  if (params.event_id) query.event_id = params.event_id
  if (params.scope) query.scope = params.scope
  if (params.category) query.category = params.category
  if (params.focus) query.focus = params.focus
  const res = await http.get('/exports', { params: query, responseType: 'blob' })
  const disposition = String(res.headers?.['content-disposition'] || '')
  let filename = ''
  const utf8Match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  const normalMatch = disposition.match(/filename="?([^";]+)"?/i)
  if (utf8Match) {
    try {
      filename = decodeURIComponent(utf8Match[1])
    } catch {
      filename = utf8Match[1]
    }
  } else if (normalMatch) {
    filename = normalMatch[1]
  }
  if (!filename) {
    const label = exportTypeMeta[params.type]?.label || '驰援云桥报表'
    const stamp = new Date().toISOString().slice(0, 10)
    filename = `${label}_${stamp}.${params.format}`
  }
  const blob = new Blob([res.data], {
    type: String(res.headers?.['content-type'] || 'application/octet-stream'),
  })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
  exportHistory.unshift({
    id: `${Date.now()}-${Math.random()}`,
    filename,
    type: params.type,
    typeLabel: exportTypeMeta[params.type]?.label || params.type,
    format: params.format,
    created_at: new Date().toISOString(),
  })
  if (exportHistory.length > 20) exportHistory.splice(20)
  localStorage.setItem('rl_export_history', JSON.stringify(exportHistory))
  return filename
}
