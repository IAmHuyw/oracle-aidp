import { friendlyError } from './format'

const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '')

// Clean up any legacy localStorage token left from pre-HttpOnly Cookie versions
if (typeof window !== 'undefined') {
  try {
    window.localStorage.removeItem('vab_auth_token')
  } catch {
    // Ignore storage access errors
  }
}

export function getAuthToken() {
  return ''
}

export function setAuthToken() {}

export function clearAuthToken() {}

export async function req(url, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  }
  let res
  try {
    res = await fetch(`${BASE}${url}`, {
      ...options,
      credentials: 'include', // Send HttpOnly Cookie automatically (ISS-06)
      headers,
    })
  } catch (netErr) {
    const err = new Error(friendlyError(netErr))
    err.status = 0
    throw err
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && !url.startsWith('/auth/login') && !url.startsWith('/auth/me')) {
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('vab:unauthorized'))
      }
    }
    const rawDetail = Array.isArray(data.detail)
      ? data.detail.map((x) => x.msg).join(', ')
      : data.detail || `HTTP ${res.status}`
    const err = new Error(friendlyError(rawDetail))
    err.status = res.status
    throw err
  }
  return data
}

function withTokenQs(qs) {
  // HttpOnly Cookie is sent automatically by the browser on export downloads (no ?token= leak in URL)
  return qs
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
  getDashboard: (username, period = '12/2026', branchId = 'ALL', region = 'ALL') =>
    req(
      `/dashboard?username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}&branch_id=${encodeURIComponent(branchId || 'ALL')}&region=${encodeURIComponent(region || 'ALL')}`,
    ),
  getDashboardExportUrl: (username, period = '12/2026', branchId = 'ALL') =>
    `${BASE}/dashboard/export?${withTokenQs(`username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}&branch_id=${encodeURIComponent(branchId || 'ALL')}`)}`,
  exportDashboardUrl: (username, period = '12/2026', branchId = 'ALL') =>
    `${BASE}/dashboard/export?${withTokenQs(`username=${encodeURIComponent(username)}&period=${encodeURIComponent(period)}&branch_id=${encodeURIComponent(branchId || 'ALL')}`)}`,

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
  exportAiPerformanceUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/ai-performance/export?${withTokenQs(qs)}`
  },
  exportRmPortfolioUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/rm-portfolio/export?${withTokenQs(qs)}`
  },
  exportLeadsUrl: (params) => {
    const qs = new URLSearchParams(params).toString()
    return `${BASE}/leads/export?${withTokenQs(qs)}`
  },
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
  getCustomerConsent: (cif) =>
    req(`/customers/${encodeURIComponent(cif)}/consent`),
  updateCustomerConsent: (cif, payload) =>
    req(`/customers/${encodeURIComponent(cif)}/consent`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  replayCustomerDecision: (cif, decisionId) =>
    req(`/customers/${encodeURIComponent(cif)}/decisions/${encodeURIComponent(decisionId)}/replay`),
  getActionCatalog: () => req('/catalog/actions'),
  getOfferCatalog: () => req('/catalog/offers'),
  reevaluateDueCustomers: () => req('/customers/reevaluate-due', { method: 'POST' }),
  createCarePlan: (cif, payload) =>
    req(`/customers/${encodeURIComponent(cif)}/care-plan`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recordIncidentFollowup: (cif, payload) =>
    req(`/customers/${encodeURIComponent(cif)}/follow-up`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  closeIncident: (cif, payload) =>
    req(`/customers/${encodeURIComponent(cif)}/incidents/close`, {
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
  listAgents: (username) =>
    req(`/agent/agents?username=${encodeURIComponent(username)}`),
  createAgent: (payload) =>
    req('/agent/agents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAgent: (agentId, payload) =>
    req(`/agent/agents/${encodeURIComponent(agentId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  publishAgent: (agentId, status, username) =>
    req(`/agent/agents/${encodeURIComponent(agentId)}/publish`, {
      method: 'POST',
      body: JSON.stringify({ status, username }),
    }),
  cloneAgent: (agentId, username) =>
    req(`/agent/agents/${encodeURIComponent(agentId)}/clone?username=${encodeURIComponent(username)}`, {
      method: 'POST',
    }),
  deleteAgent: (agentId, username) =>
    req(`/agent/agents/${encodeURIComponent(agentId)}?username=${encodeURIComponent(username)}`, {
      method: 'DELETE',
    }),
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

  listUsers: () => req('/admin/users'),
  createUser: (payload) =>
    req('/admin/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateUser: (targetUsername, payload) =>
    req(`/admin/users/${encodeURIComponent(targetUsername)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  setUserStatus: (targetUsername, isActive) =>
    req(`/admin/users/${encodeURIComponent(targetUsername)}/status`, {
      method: 'POST',
      body: JSON.stringify({ is_active: isActive }),
    }),
  resetUserPassword: (targetUsername, newPassword) =>
    req(`/admin/users/${encodeURIComponent(targetUsername)}/reset-password`, {
      method: 'POST',
      body: JSON.stringify({ new_password: newPassword }),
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
  getAiPerformanceProposals: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/ai-performance/proposals?${qs}`)
  },
  saveRecommendationFeedback: (payload) =>
    req('/recommendations/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listRecommendationFeedback: (username, cif = '') =>
    req(`/recommendations/feedback?username=${encodeURIComponent(username)}${cif ? `&cif=${encodeURIComponent(cif)}` : ''}`),
  listAlerts: (username) => req(`/alerts?username=${encodeURIComponent(username)}`),
  updateAlertStatus: (alertId, status, username) =>
    req(`/alerts/${encodeURIComponent(alertId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, username }),
    }),
  simulateAlert: (payload) =>
    req('/alerts/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getAuditLogs: (username, params = {}) => {
    const qs = new URLSearchParams({ username, ...params }).toString()
    return req(`/audit-logs?${qs}`)
  },
  getPolicies: () => req('/policies'),
  listLeads: (username) => req(`/leads?username=${encodeURIComponent(username)}`),
  createLead: (payload) =>
    req('/leads', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getLeadEvents: (leadId) => req(`/leads/${encodeURIComponent(leadId)}/events`),
  setLeadCallback: (leadId, payload) =>
    req(`/leads/${encodeURIComponent(leadId)}/callback`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  updateLeadStatus: (leadId, statusOrPayload, username) => {
    const body =
      typeof statusOrPayload === 'object' && statusOrPayload !== null
        ? statusOrPayload
        : { status: statusOrPayload, username }
    return req(`/leads/${encodeURIComponent(leadId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    })
  },
  deleteLead: (leadId, username = 'admin_vietabank') =>
    req(`/leads/${encodeURIComponent(leadId)}?username=${encodeURIComponent(username)}`, {
      method: 'DELETE',
    }),

  // Enterprise Knowledge Data Platform (KBM V2 via authenticated Core AI proxy)
  kbHealth: () => req('/kb/health'),
  listKbConsumers: () => req('/kb/consumers'),
  createKbConsumer: (payload) =>
    req('/kb/consumers', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateKbConsumer: (appId, payload) =>
    req(`/kb/consumers/${encodeURIComponent(appId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  getKbTaxonomy: (includeInactive = false) =>
    req(`/kb/taxonomy${includeInactive ? '?include_inactive=true' : ''}`),
  createKbTaxonomyItem: (kind, payload) =>
    req(`/kb/taxonomy/${encodeURIComponent(kind)}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateKbTaxonomyItem: (kind, itemId, payload) =>
    req(`/kb/taxonomy/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deprecateKbTaxonomyItem: (kind, itemId) =>
    req(`/kb/taxonomy/${encodeURIComponent(kind)}/${encodeURIComponent(itemId)}`, {
      method: 'DELETE',
    }),
  listKbDocuments: (params = {}) => {
    const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''))
    const qs = new URLSearchParams(clean).toString()
    return req(`/kb/documents${qs ? `?${qs}` : ''}`)
  },
  uploadKbDocument: async (formData) => {
    const res = await fetch(`${BASE}/kb/documents`, {
      method: 'POST',
      credentials: 'include',
      body: formData,
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `Lỗi HTTP ${res.status}`)
    return data
  },
  listKbDocumentVersions: (docId) =>
    req(`/kb/documents/${encodeURIComponent(docId)}/versions`),
  createKbDocumentVersion: async (docId, formData) => {
    const res = await fetch(`${BASE}/kb/documents/${encodeURIComponent(docId)}/versions`, {
      method: 'POST',
      credentials: 'include',
      body: formData,
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `Lỗi HTTP ${res.status}`)
    return data
  },
  previewKbChunks: (docId, versionId = null) =>
    req(`/kb/documents/${encodeURIComponent(docId)}/chunks${versionId ? `?version_id=${encodeURIComponent(versionId)}` : ''}`),
  updateKbDocument: (docId, payload) =>
    req(`/kb/documents/${encodeURIComponent(docId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  approveKbDocument: (docId) =>
    req(`/kb/documents/${encodeURIComponent(docId)}/approve`, {
      method: 'POST',
    }),
  deleteKbDocument: (docId) =>
    req(`/kb/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    }),
  submitKbFeedback: (payload) =>
    req('/kb/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  chatKb: (payload) =>
    req('/kb/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  listKbAudit: (limit = 40) => req(`/kb/audit?limit=${limit}`),
  kbFileUrl: (docId, page = 1, versionId = null) =>
    `${BASE}/kb/documents/${encodeURIComponent(docId)}/file${versionId ? `?version_id=${encodeURIComponent(versionId)}` : ''}#page=${page}&navpanes=0&view=FitH`,
  kbFileDownloadUrl: (docId, versionId = null) =>
    `${BASE}/kb/documents/${encodeURIComponent(docId)}/file${versionId ? `?version_id=${encodeURIComponent(versionId)}` : ''}`,
}
