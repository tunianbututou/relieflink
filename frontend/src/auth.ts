import { computed, reactive } from 'vue'

export interface UserInfo {
  id: number | string
  name: string
  account?: string
  phone?: string
  avatar?: string
  roles: string[]
  org_id?: number | string
  org_name?: string
  verified?: boolean
  locality_region?: string
  credit_score?: number
  points?: number
  volunteer_hours?: number
  badges?: any[]
  [key: string]: any
}

function readUser(): UserInfo | null {
  try {
    const raw = localStorage.getItem('rl_user')
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export const authState = reactive<{ token: string; user: UserInfo | null }>({
  token: localStorage.getItem('rl_token') || '',
  user: readUser(),
})

export function setAuth(token: string, user: UserInfo) {
  authState.token = token
  authState.user = user
  localStorage.setItem('rl_token', token)
  localStorage.setItem('rl_user', JSON.stringify(user))
}

export function updateUser(user: UserInfo) {
  authState.user = user
  localStorage.setItem('rl_user', JSON.stringify(user))
}

export function clearAuth() {
  authState.token = ''
  authState.user = null
  localStorage.removeItem('rl_token')
  localStorage.removeItem('rl_user')
}

export function hasRole(...roles: string[]) {
  if (!authState.user) return false
  const userRoles = authState.user.roles || []
  return roles.some((role) => userRoles.includes(role))
}

const rolePriority = ['admin', 'warehouse', 'reviewer', 'demand', 'volunteer', 'donor']
export const primaryRole = computed(() => {
  const roles = authState.user?.roles || []
  return rolePriority.find((role) => roles.includes(role)) || roles[0] || 'donor'
})

window.addEventListener('auth:unauthorized', () => {
  authState.token = ''
  authState.user = null
})
