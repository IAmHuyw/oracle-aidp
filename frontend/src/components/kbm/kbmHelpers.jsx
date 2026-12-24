import React, { useEffect, useState } from 'react'
import { kbmApi } from '../../lib/kbmApi'

export function fmtTime(ts) {
  if (!ts) return '—'
  const d = new Date(ts)
  const dd = String(d.getDate()).padStart(2, '0')
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const hh = String(d.getHours()).padStart(2, '0')
  const mi = String(d.getMinutes()).padStart(2, '0')
  return `${dd}/${mm}/${d.getFullYear()} ${hh}:${mi}`
}

export function fmtBytes(b) {
  if (!b) return '0 KB'
  if (b < 1024) return `${b} B`
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / (1024 * 1024)).toFixed(2)} MB`
}

const STEP_LABELS = {
  parse: 'Đọc cấu trúc tài liệu',
  ocr: 'Nhận diện chữ trong ảnh',
  chunk: 'Chia nội dung thành đoạn',
  metadata: 'Gắn thông tin và phạm vi quyền',
  embed: 'Chuẩn bị nội dung cho AI',
  index: 'Đưa vào kho tìm kiếm',
}

/** Business wording for a processing step (the server keeps the technical name) */
export function stepLabel(step) {
  return STEP_LABELS[step?.key || step?.step] || step?.label || 'Đang xử lý'
}

export function stepDetail(text) {
  return String(text || '')
    .replace(/\s*và vector\s*\([^)]*\)/i, '')
    .replace(/Đang chờ worker/i, 'Đang chờ')
    .replace(/Thực hiện cùng bước Embedding/i, 'Thực hiện cùng bước chuẩn bị nội dung cho AI')
    .replace(/\s*qua AI Gateway/i, '')
    .replace(/OCR trích xuất/i, 'Đã nhận diện')
    .replace(/bỏ qua OCR/i, 'không cần nhận diện chữ')
    .replace(/\s*\(timeout\)/i, '')
}

export function stepDuration(ms) {
  if (!ms) return '—'
  return ms < 1000 ? 'Dưới 1 giây' : `${(ms / 1000).toFixed(1).replace('.', ',')} giây`
}

export function fileIconClass(fmt) {
  const f = String(fmt || '').toUpperCase()
  if (f === 'PDF') return 'pdf'
  if (f === 'DOCX' || f === 'DOC') return 'docx'
  if (f === 'XLSX' || f === 'XLS' || f === 'CSV') return 'xlsx'
  if (f === 'PNG' || f === 'JPG' || f === 'JPEG') return 'img'
  return ''
}

export function roleLabel(role) {
  return (
    {
      MEMBER: 'Thành viên',
      MANAGER: 'Quản lý kho',
      REVIEWER: 'Người kiểm duyệt',
      ADMIN: 'Quản trị hệ thống',
      OWNER: 'Chủ sở hữu',
    }[role] || role
  )
}

export function getDisplayName(accounts, username) {
  const acc = (accounts || []).find((a) => a.username === username)
  return acc?.display_name || username || '—'
}

export function UserAvatar({ accounts, username }) {
  const name = getDisplayName(accounts, username)
  const parts = String(name).trim().split(/\s+/).filter(Boolean)
  const initials =
    parts.length >= 2
      ? `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
      : String(name).slice(0, 2).toUpperCase()
  return (
    <span
      className="kbm-avatar"
      style={{ background: 'var(--kbm-surface-subtle)', color: 'var(--kbm-text-muted)', border: '1px solid var(--kbm-border)' }}
      title={name}
    >
      {initials}
    </span>
  )
}

export function BadgeUpload({ status }) {
  const map = {
    PENDING: ['neutral', 'Chờ tải'],
    UPLOADING: ['info', 'Đang tải'],
    UPLOADED: ['ok', 'Đã tải'],
    FAILED: ['err', 'Lỗi tải'],
  }
  const [cls, txt] = map[status] || ['neutral', status || '—']
  return (
    <span className={`kbm-badge ${cls}`}>
      <span className="dot" />
      {txt}
    </span>
  )
}

export function BadgeAi({ status }) {
  const map = {
    QUEUED: ['neutral', 'Đang chờ'],
    PROCESSING: ['info', 'Đang xử lý'],
    READY: ['ok', 'Sẵn sàng'],
    FAILED: ['err', 'Thất bại'],
    CANCELLED: ['neutral', 'Đã hủy'],
  }
  const [cls, txt] = map[status] || ['neutral', status || '—']
  return (
    <span className={`kbm-badge ${cls}`}>
      <span className="dot" />
      {txt}
    </span>
  )
}

const PUBLISH_STATUS = {
  PERSONAL: ['neutral', 'Cá nhân'],
  DRAFT: ['neutral', 'Bản nháp'],
  PENDING_REVIEW: ['warn', 'Chờ duyệt'],
  CHANGES_REQUESTED: ['err', 'Cần chỉnh sửa'],
  APPROVED: ['ok', 'Đã phê duyệt'],
  UNPUBLISHED: ['neutral', 'Ngừng xuất bản'],
  REJECTED: ['err', 'Từ chối'],
}

export function publishLabel(status) {
  return PUBLISH_STATUS[status]?.[1] || '—'
}

export function BadgePublish({ status }) {
  const [cls, txt] = PUBLISH_STATUS[status] || ['neutral', status || '—']
  return <span className={`kbm-badge ${cls}`}>{txt}</span>
}

export function getActiveVersion(doc) {
  if (!doc?.versions?.length) return null
  if (doc.activeVersionId) {
    const found = doc.versions.find((v) => v.id === doc.activeVersionId)
    if (found) return found
  }
  return null
}

export function getLatestVersion(doc) {
  if (!doc?.versions?.length) return null
  return doc.versions[doc.versions.length - 1]
}

export function getDisplayVersion(doc) {
  return getActiveVersion(doc) || getLatestVersion(doc)
}

export function getSpaceName(spaces, meUsername, spaceId) {
  if (!spaceId) return ''
  if (spaceId === `personal_${meUsername}`) return 'Kho của tôi'
  if (spaceId.startsWith('personal_')) return `Kho cá nhân · ${spaceId.slice('personal_'.length)}`
  return (spaces || []).find((s) => s.id === spaceId)?.name || spaceId
}

export function getFolderAncestors(folders, folderId) {
  const byId = Object.fromEntries((folders || []).map((f) => [f.id, f]))
  const out = []
  const seen = new Set()
  let cur = folderId
  while (cur && !seen.has(cur)) {
    seen.add(cur)
    const f = byId[cur]
    if (!f) break
    out.push(f)
    cur = f.parentId
  }
  return out
}

export function SideBySideDiffView({ docId, verAId, verBId }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState('')
  const [filter, setFilter] = useState('ALL')

  useEffect(() => {
    if (!docId || !verAId || !verBId) return
    let alive = true
    setLoading(true)
    setErr('')
    kbmApi
      .compareVersions(docId, verAId, verBId)
      .then((res) => {
        if (alive) setData(res)
      })
      .catch((e) => {
        if (alive) setErr(e.message || 'Không thể tải dữ liệu đối chiếu.')
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [docId, verAId, verBId])

  if (loading) {
    return <div className="kbm-empty">Đang phân tích khác biệt giữa hai phiên bản...</div>
  }
  if (err || !data) {
    return <div className="kbm-notice err">{err || 'Không có dữ liệu đối chiếu.'}</div>
  }

  const { diff, aiSummary, verA, verB } = data
  const changedCount = diff.stats.add + diff.stats.mod + diff.stats.del
  const rows =
    filter === 'ALL'
      ? diff.rows
      : filter === 'CHANGED'
        ? diff.rows.filter((r) => r.type !== 'same')
        : diff.rows.filter((r) => r.type === filter)

  return (
    <div>
      <div className="kbm-diff-summary">
        <div className="kbm-diff-summary-head">
          <span>Tóm tắt AI</span>
          <span className="kbm-badge neutral">Tham khảo</span>
        </div>
        <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12.2, color: 'var(--kbm-text-body)' }}>
          {(aiSummary.highlights || []).map((h, i) => (
            <li key={i} style={{ marginBottom: 2 }}>
              {h}
            </li>
          ))}
        </ul>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap', marginBottom: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
          {[
            ['ALL', `Tất cả (${diff.rows.length})`],
            ['CHANGED', `Thay đổi (${changedCount})`],
            ['add', `+${diff.stats.add}`],
            ['mod', `~${diff.stats.mod}`],
            ['del', `-${diff.stats.del}`],
            ['same', `Giữ nguyên (${diff.stats.same})`],
          ].map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              className={`kbm-btn xs ${filter === k ? 'primary' : ''}`}
              onClick={() => setFilter(k)}
            >
              {lbl}
            </button>
          ))}
        </div>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table className="kbm-diff-table">
          <thead>
            <tr>
              <th style={{ width: '50%' }}>
                v{verA.versionNo} · {verA.createdBy} · {verA.effectiveDate}
              </th>
              <th style={{ width: '50%' }}>
                v{verB.versionNo} · {verB.createdBy} · {verB.effectiveDate}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((r, i) => (
                <tr key={i}>
                  <td className={r.type === 'del' ? 'kbm-diff-del' : r.type === 'mod' ? 'kbm-diff-mod' : ''}>
                    <span className="kbm-diff-ln">{r.leftNo ?? ''}</span>
                    {r.type === 'del' && <span className="kbm-diff-tag del">-</span>}
                    {r.type === 'mod' && <span className="kbm-diff-tag mod">~</span>}
                    {r.left}
                  </td>
                  <td className={r.type === 'add' ? 'kbm-diff-add' : r.type === 'mod' ? 'kbm-diff-mod' : ''}>
                    <span className="kbm-diff-ln">{r.rightNo ?? ''}</span>
                    {r.type === 'add' && <span className="kbm-diff-tag add">+</span>}
                    {r.type === 'mod' && <span className="kbm-diff-tag mod">~</span>}
                    {r.right}
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={2} style={{ textAlign: 'center', color: 'var(--kbm-text-muted)', padding: 16 }}>
                  Không có thay đổi.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
