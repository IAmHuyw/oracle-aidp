const BASE = '/api'

async function req(url, options = {}) {
  const res = await fetch(`${BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = new Error(data.detail || `HTTP ${res.status}`)
    err.status = res.status
    throw err
  }
  return data
}

export const api = {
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
    `${BASE}/dashboard/export?username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}`,
  exportDashboardUrl: (username, period = '06/2026') =>
    `${BASE}/dashboard/export?username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}`,

  listCustomers: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/customers?${qs}`)
  },
  getCustomersExportUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/customers/export?${qs}`
  },
  exportCustomersUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/customers/export?${qs}`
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
