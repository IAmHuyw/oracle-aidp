const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '')
const TOKEN_KEY = 'vab_auth_token'

export function getAuthToken() {
  if (typeof window === 'undefined') return ''
  return window.localStorage.getItem(TOKEN_KEY) || ''
}

export function setAuthToken(token) {
  if (typeof window === 'undefined') return
  if (token) window.localStorage.setItem(TOKEN_KEY, token)
  else window.localStorage.removeItem(TOKEN_KEY)
}

export function clearAuthToken() {
  if (typeof window === 'undefined') return
  window.localStorage.removeItem(TOKEN_KEY)
}

async function req(url, options = {}) {
  const token = getAuthToken()
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  }
  const res = await fetch(`${BASE}${url}`, {
    ...options,
    headers,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && !url.startsWith('/auth/login')) {
      clearAuthToken()
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('vab:unauthorized'))
      }
    }
    const err = new Error(data.detail || `HTTP ${res.status}`)
    err.status = res.status
    throw err
  }
  return data
}

function withTokenQs(qs) {
  const token = getAuthToken()
  if (!token) return qs
  return qs ? `${qs}&token=${encodeURIComponent(token)}` : `token=${encodeURIComponent(token)}`
}

export const api = {
  // Authentication
  login: (username, password) =>
    req('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  getMe: () => req('/auth/me'),
  logout: () => req('/auth/logout', { method: 'POST' }),
  getAuthAccounts: () => req('/auth/accounts'),

  getStatus: () => req('/system/status'),
  connectAidp: (profile_json, share_name) =>
    req('/system/connect-aidp', {
      method: 'POST',
      body: JSON.stringify({ profile_json, share_name }),
    }),
  reloadAidp: () => req('/system/reload-aidp', { method: 'POST' }),
  getUsers: () => req('/users'),
  getDashboard: (username, period = '06/2026') =>
    req(`/dashboard?username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}`),
  getDashboardExportUrl: (username, period = '06/2026') =>
    `${BASE}/dashboard/export?${withTokenQs(`username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}`)}`,
  exportDashboardUrl: (username, period = '06/2026') =>
    `${BASE}/dashboard/export?${withTokenQs(`username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}`)}`,

  listCustomers: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/customers?${qs}`)
  },
  getCustomersExportUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/customers/export?${withTokenQs(qs)}`
  },
  exportCustomersUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/customers/export?${withTokenQs(qs)}`
  },
  createCustomer: (payload) =>
    req('/customers', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  bulkNote: (payload) =>
    req('/customers/bulk-note', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  bulkAssignRm: (payload) =>
    req('/customers/bulk-assign-rm', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getCustomer: (cif, username) =>
    req(`/customers/${encodeURIComponent(cif)}?username=${encodeURIComponent(username)}`),
  createCarePlan: (cif, payload) =>
    req(`/customers/${encodeURIComponent(cif)}/care-plan`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  chatAi: (cif, question, username) =>
    req('/chat', {
      method: 'POST',
      body: JSON.stringify({ cif, question, username }),
    }),

  getAgentCatalog: (username) =>
    req(`/agent/catalog?username=${encodeURIComponent(username)}`),
  agentChat: (payload) =>
    req('/agent/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  sendAgentFeedback: (payload) =>
    req('/agent/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyzeSmartNote: (arg1, raw_content, username) => {
    const payload = typeof arg1 === 'object' && arg1 !== null ? arg1 : { cif: arg1, raw_content, username }
    return req('/smart-notes/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },
  listSmartNotes: (username, cif = '') =>
    req(`/smart-notes?username=${encodeURIComponent(username)}${cif ? `&cif=${encodeURIComponent(cif)}` : ''}`),
  saveSmartNote: (payload) =>
    req('/smart-notes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRmPortfolio: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/rm-portfolio?${qs}`)
  },
  updateWorkQueue: (payload) =>
    req('/rm-portfolio/work-queue', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getAiPerformance: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/ai-performance?${qs}`)
  },

  getAuditLogs: (username) => req(`/audit-logs?username=${encodeURIComponent(username)}`),
  getPolicies: () => req('/policies'),
  listLeads: (username) => req(`/leads?username=${encodeURIComponent(username)}`),
  createLead: (payload) =>
    req('/leads', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteLead: (leadId, username = 'admin_vietabank') =>
    req(`/leads/${encodeURIComponent(leadId)}?username=${encodeURIComponent(username)}`, {
      method: 'DELETE',
    }),
}
