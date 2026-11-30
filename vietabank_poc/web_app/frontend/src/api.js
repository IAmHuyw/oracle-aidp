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
  getDashboard: (username) => req(`/dashboard?username=${encodeURIComponent(username)}`),
  listCustomers: (params) => {
    const qs = new URLSearchParams(params).toString()
    return req(`/customers?${qs}`)
  },
  getCustomer: (cif, username) =>
    req(`/customers/${encodeURIComponent(cif)}?username=${encodeURIComponent(username)}`),
  chatAi: (cif, question, username) =>
    req('/chat', {
      method: 'POST',
      body: JSON.stringify({ cif, question, username }),
    }),
  getPolicies: () => req('/policies'),
  listLeads: (username) => req(`/leads?username=${encodeURIComponent(username)}`),
  createLead: (payload) =>
    req('/leads', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteLead: (leadId) => req(`/leads/${encodeURIComponent(leadId)}`, { method: 'DELETE' }),
}
