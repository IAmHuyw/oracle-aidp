import { req } from './api'

const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api').replace(/\/+$/, '')

/**
 * Upload files via XHR so the UI reports REAL upload transfer percentage (never fake progress!).
 */
function uploadWithProgress(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE}/kbm/upload`, true)
    xhr.withCredentials = true
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable && typeof onProgress === 'function') {
        onProgress(Math.min(100, Math.round((ev.loaded / ev.total) * 100)))
      }
    }
    xhr.onload = () => {
      let data = {}
      try {
        data = JSON.parse(xhr.responseText || '{}')
      } catch {
        data = {}
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data)
      } else {
        reject(new Error(data.detail || `Lỗi tải lên HTTP ${xhr.status}`))
      }
    }
    xhr.onerror = () => reject(new Error('Không thể kết nối máy chủ khi tải tệp lên.'))
    xhr.send(formData)
  })
}

export const kbmApi = {
  getWorkspace: () => req('/kbm/workspace'),

  createFolder: (name, spaceId, parentId = null) =>
    req('/kbm/folders', {
      method: 'POST',
      body: JSON.stringify({ name, spaceId, parentId }),
    }),

  renameItem: (itemId, isFolder, name) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/rename`, {
      method: 'PATCH',
      body: JSON.stringify({ isFolder, name }),
    }),

  toggleStar: (itemId, isFolder) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/star`, {
      method: 'POST',
      body: JSON.stringify({ isFolder }),
    }),

  moveItem: (itemId, isFolder, targetSpaceId, targetFolderId = null) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/move`, {
      method: 'POST',
      body: JSON.stringify({ isFolder, targetSpaceId, targetFolderId }),
    }),

  addShare: (itemId, isFolder, targetType, targetId, role) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/share`, {
      method: 'POST',
      body: JSON.stringify({ isFolder, targetType, targetId, role }),
    }),

  addShares: (itemId, isFolder, targets, role) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/share`, {
      method: 'POST',
      body: JSON.stringify({ isFolder, targets, role }),
    }),

  revokeShare: (itemId, isFolder, targetType, targetId) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/revoke-share`, {
      method: 'POST',
      body: JSON.stringify({ isFolder, targetType, targetId }),
    }),

  softDelete: (itemId, isFolder) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/trash`, {
      method: 'POST',
      body: JSON.stringify({ isFolder }),
    }),

  restoreFromTrash: (itemId, isFolder) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/restore`, {
      method: 'POST',
      body: JSON.stringify({ isFolder }),
    }),

  permanentDelete: (itemId, isFolder) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}?is_folder=${isFolder ? 'true' : 'false'}`, {
      method: 'DELETE',
    }),

  submitToOrg: (itemId, isFolder, targetSpaceId, targetFolderId, note) =>
    req(`/kbm/items/${encodeURIComponent(itemId)}/submit-org`, {
      method: 'POST',
      body: JSON.stringify({ isFolder, targetSpaceId, targetFolderId, note }),
    }),

  setDomains: (docId, domainCodes) =>
    req(`/kbm/documents/${encodeURIComponent(docId)}/domains`, {
      method: 'PUT',
      body: JSON.stringify({ domainCodes }),
    }),

  recordOpen: (docId) =>
    req(`/kbm/documents/${encodeURIComponent(docId)}/open`, { method: 'POST' }),

  copyDoc: (docId) =>
    req(`/kbm/documents/${encodeURIComponent(docId)}/copy`, { method: 'POST' }),

  unpublishDoc: (docId) =>
    req(`/kbm/documents/${encodeURIComponent(docId)}/unpublish`, { method: 'POST' }),

  checkConflicts: (spaceId, folderId, filenames) =>
    req('/kbm/check-conflicts', {
      method: 'POST',
      body: JSON.stringify({ spaceId, folderId, filenames }),
    }),

  uploadFiles: (entries, targetSpaceId, targetFolderId, { changeReason = '', effectiveDate = '', domainCodes = [], onProgress } = {}) => {
    const fd = new FormData()
    fd.append('target_space_id', targetSpaceId)
    fd.append('target_folder_id', targetFolderId || '')
    fd.append('change_reason', changeReason)
    fd.append('effective_date', effectiveDate)
    const meta = []
    entries.forEach((entry) => {
      const fileObj =
        entry.file instanceof File
          ? entry.file
          : new File([entry.content || ''], entry.name, { type: 'text/plain;charset=utf-8' })
      fd.append('files', fileObj, entry.name)
      meta.push({
        name: entry.name,
        relativeFolder: entry.relativeFolder || '',
        dupAction: entry.dupAction || '',
        changeReason: entry.changeReason || changeReason,
        effectiveDate: entry.effectiveDate || effectiveDate,
        simulateFailStep: entry.simulateFailStep ?? null,
        domainCodes,
      })
    })
    fd.append('metadata_json', JSON.stringify(meta))
    return uploadWithProgress(fd, onProgress)
  },

  composeDoc: (payload) =>
    req('/kbm/compose', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  createNewVersion: async (docId, { content, changeReason, effectiveDate, file }) => {
    const fd = new FormData()
    fd.append('content', content || '')
    fd.append('change_reason', changeReason || 'Cập nhật phiên bản mới')
    fd.append('effective_date', effectiveDate || '')
    if (file) fd.append('file', file, file.name)
    const res = await fetch(`${BASE}/kbm/documents/${encodeURIComponent(docId)}/versions`, {
      method: 'POST',
      credentials: 'include',
      body: fd,
    })
    const data = await res.json().catch(() => ({}))
    if (!res.ok) throw new Error(data.detail || `Lỗi HTTP ${res.status}`)
    return data
  },

  restoreVersion: (docId, versionId) =>
    req(`/kbm/documents/${encodeURIComponent(docId)}/versions/${encodeURIComponent(versionId)}/restore`, {
      method: 'POST',
    }),

  compareVersions: (docId, verA, verB) =>
    req(
      `/kbm/documents/${encodeURIComponent(docId)}/compare?ver_a=${encodeURIComponent(verA)}&ver_b=${encodeURIComponent(verB)}`,
    ),

  getDownloadUrl: (docId, versionId = '') =>
    `${BASE}/kbm/documents/${encodeURIComponent(docId)}/download${versionId ? `?version_id=${encodeURIComponent(versionId)}` : ''}`,

  fetchFileBlob: async (docId, versionId = '') => {
    const url = `${BASE}/kbm/documents/${encodeURIComponent(docId)}/file${versionId ? `?version_id=${encodeURIComponent(versionId)}` : ''}`
    const res = await fetch(url, { credentials: 'include' })
    if (!res.ok) throw new Error(`Không thể tải tệp xem trước (HTTP ${res.status})`)
    const blob = await res.blob()
    const filename = res.headers.get('content-disposition')?.match(/filename\*=UTF-8''([^;]+)/i)?.[1]
    return {
      fileName: filename ? decodeURIComponent(filename) : '',
      blobUrl: URL.createObjectURL(blob),
      contentType: res.headers.get('content-type') || blob.type || '',
    }
  },

  retryJob: (jobId) => req(`/kbm/queue/${encodeURIComponent(jobId)}/retry`, { method: 'POST' }),
  retryAll: (scope = 'mine') =>
    req('/kbm/queue/retry-all', { method: 'POST', body: JSON.stringify({ scope }) }),
  cancelJob: (jobId) => req(`/kbm/queue/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' }),

  decideReview: (reviewId, decision, reason = '') =>
    req(`/kbm/reviews/${encodeURIComponent(reviewId)}/decide`, {
      method: 'POST',
      body: JSON.stringify({ decision, reason }),
    }),
  batchApprove: (reviewIds) =>
    req('/kbm/reviews/batch-approve', {
      method: 'POST',
      body: JSON.stringify({ reviewIds }),
    }),
  resubmitReview: (reviewId, content, note) =>
    req(`/kbm/reviews/${encodeURIComponent(reviewId)}/resubmit`, {
      method: 'POST',
      body: JSON.stringify({ content, note }),
    }),

  previewRagScope: (scope) =>
    req('/kbm/ask/preview-scope', { method: 'POST', body: JSON.stringify({ scope }) }),
  askAi: (question, scope) =>
    req('/kbm/ask', { method: 'POST', body: JSON.stringify({ question, scope }) }),

  addSpaceMember: (spaceId, targetType, targetId, role) =>
    req(`/kbm/spaces/${encodeURIComponent(spaceId)}/members`, {
      method: 'POST',
      body: JSON.stringify({ targetType, targetId, role }),
    }),
  removeSpaceMember: (spaceId, targetType, targetId, role) =>
    req(
      `/kbm/spaces/${encodeURIComponent(spaceId)}/members?target_type=${encodeURIComponent(targetType)}&target_id=${encodeURIComponent(targetId)}&role=${encodeURIComponent(role)}`,
      { method: 'DELETE' },
    ),

  addConnector: (payload) =>
    req('/kbm/connectors', { method: 'POST', body: JSON.stringify(payload) }),
  syncConnector: (connectorId) =>
    req(`/kbm/connectors/${encodeURIComponent(connectorId)}/sync`, { method: 'POST' }),

  updateSettings: (payload) =>
    req('/kbm/settings', { method: 'PATCH', body: JSON.stringify(payload) }),
  resetDemo: () => req('/kbm/reset-demo', { method: 'POST' }),
}
