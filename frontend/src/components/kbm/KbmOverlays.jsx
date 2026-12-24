import React, { useEffect, useMemo, useRef, useState } from 'react'
import { kbmApi } from '../../lib/kbmApi'
import { fmtDate } from '../../lib/format'
import { api } from '../../lib/api'
import { SourceList, renderCited } from '../Citations'
import { useDialogAccessibility } from '../OverlayPrimitives'
import {
  BadgeAi,
  BadgePublish,
  BadgeUpload,
  SideBySideDiffView,
  fmtBytes,
  fmtTime,
  getActiveVersion,
  getDisplayName,
  getDisplayVersion,
  getFolderAncestors,
  getLatestVersion,
  getSpaceName,
  publishLabel,
  stepDetail,
  stepDuration,
  stepLabel,
} from './kbmHelpers'

function renderAiText(text) {
  if (!text) return null
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={i}>{part.slice(2, -2)}</strong>
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={i} className="kbm-mono" style={{ padding: '1px 4px', borderRadius: 4, background: 'var(--kbm-surface-subtle)' }}>
          {part.slice(1, -1)}
        </code>
      )
    }
    return <React.Fragment key={i}>{part}</React.Fragment>
  })
}

let domainsRequest = null

// Business domains from the KBM taxonomy; null while loading, [] when unavailable
function useBusinessDomains() {
  const [domains, setDomains] = useState(null)
  useEffect(() => {
    let alive = true
    domainsRequest ??= api.getKbTaxonomy().then((t) => t.business_domains || [])
    domainsRequest
      .then((list) => alive && setDomains(list))
      .catch(() => {
        domainsRequest = null
        if (alive) setDomains([])
      })
    return () => {
      alive = false
    }
  }, [])
  return domains
}

function DomainPicker({ value, onChange, disabled = false }) {
  const domains = useBusinessDomains()
  if (!domains) return <div className="kbm-help">Đang tải danh mục nghiệp vụ...</div>
  if (!domains.length) return <div className="kbm-help">Chưa tải được danh mục nghiệp vụ. Bạn vẫn có thể tải tài liệu lên và phân loại sau.</div>
  return (
    <div className="kbm-domain-picker" role="group" aria-label="Nghiệp vụ">
      {domains.map((d) => {
        const on = value.includes(d.code)
        return (
          <button
            key={d.code}
            type="button"
            className={`kbm-domain-opt ${on ? 'selected' : ''}`}
            aria-pressed={on}
            title={d.description || d.name}
            disabled={disabled}
            onClick={() => onChange(on ? value.filter((c) => c !== d.code) : [...value, d.code])}
          >
            {d.name}
          </button>
        )
      })}
    </div>
  )
}

function DomainField({ value, onChange }) {
  return (
    <div className="kbm-field">
      <label className="kbm-label">Nghiệp vụ</label>
      <DomainPicker value={value} onChange={onChange} />
      <div className="kbm-help">
        Trợ lý AI chuyên theo nghiệp vụ chỉ đọc tài liệu đã duyệt thuộc đúng nghiệp vụ của mình. Phiên bản mới giữ phân loại của tài liệu cũ.
      </div>
    </div>
  )
}

// Saves on demand so that a stray click never changes what the agents can read
function DocDomains({ doc, canEdit, onSave }) {
  const domains = useBusinessDomains()
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const codes = doc.domainCodes || []

  const save = async () => {
    setBusy(true)
    const ok = await onSave(doc.id, draft)
    setBusy(false)
    if (ok) setDraft(null)
  }

  return (
    <div style={{ marginBottom: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 7 }}>
        <div className="kbm-section-title">Nghiệp vụ</div>
        {canEdit && !draft && (
          <button type="button" className="kbm-btn ghost xs" onClick={() => setDraft(codes)}>
            Phân loại
          </button>
        )}
      </div>
      {draft ? (
        <>
          <DomainPicker value={draft} onChange={setDraft} disabled={busy} />
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6, marginTop: 8 }}>
            <button type="button" className="kbm-btn xs" disabled={busy} onClick={() => setDraft(null)}>
              Hủy
            </button>
            <button type="button" className="kbm-btn primary xs" disabled={busy} onClick={save}>
              Lưu
            </button>
          </div>
        </>
      ) : codes.length ? (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }}>
          {codes.map((c) => (
            <span key={c} className="kbm-chip">
              <span>{domains?.find((d) => d.code === c)?.name || c}</span>
            </span>
          ))}
        </div>
      ) : (
        <div style={{ fontSize: 12.2, color: 'var(--kbm-text-muted)' }}>
          Chưa phân loại, chỉ trợ lý AI tổng hợp đọc được
        </div>
      )}
    </div>
  )
}

function KbmFilePreview({ doc, ver, height = 460 }) {
  const fmt = String(doc?.format || '').toUpperCase()
  const isPdf = fmt === 'PDF'
  const isImg = ['PNG', 'JPG', 'JPEG', 'WEBP'].includes(fmt)
  const canRenderOriginal = Boolean(ver?.hasOriginalFile && (isPdf || isImg))

  const [mode, setMode] = useState(canRenderOriginal ? 'original' : 'text')
  const [blobState, setBlobState] = useState({ loading: false, url: '', error: '' })

  useEffect(() => {
    setMode(canRenderOriginal ? 'original' : 'text')
  }, [doc?.id, ver?.id, canRenderOriginal])

  useEffect(() => {
    if (!canRenderOriginal || mode !== 'original' || !doc?.id || !ver?.id) return
    let alive = true
    let createdUrl = ''
    setBlobState({ loading: true, url: '', error: '' })
    kbmApi
      .fetchFileBlob(doc.id, ver.id)
      .then(({ blobUrl }) => {
        if (!alive) {
          URL.revokeObjectURL(blobUrl)
          return
        }
        createdUrl = blobUrl
        setBlobState({ loading: false, url: blobUrl, error: '' })
      })
      .catch((err) => {
        if (alive) setBlobState({ loading: false, url: '', error: err.message || 'Không thể hiển thị tệp gốc.' })
      })
    return () => {
      alive = false
      if (createdUrl) URL.revokeObjectURL(createdUrl)
    }
  }, [canRenderOriginal, mode, doc?.id, ver?.id])

  const renderSpreadsheetText = (raw) => {
    const lines = String(raw || '').split('\n').filter((l) => l.trim())
    const hasPipes = lines.some((l) => l.includes(' | '))
    if (!hasPipes) return null
    return (
      <div style={{ overflowX: 'auto', maxHeight: height, overflowY: 'auto', border: '1px solid var(--kbm-border)', borderRadius: 8 }}>
        <table className="kbm-table">
          <tbody>
            {lines.map((ln, idx) => {
              if (ln.startsWith('===') && ln.endsWith('===')) {
                return (
                  <tr key={idx}>
                    <td colSpan={12} style={{ fontWeight: 600, background: 'var(--kbm-surface-subtle)', color: 'var(--kbm-text)' }}>
                      {ln.replace(/^=+\s*|\s*=+$/g, '')}
                    </td>
                  </tr>
                )
              }
              const cols = ln.split(' | ')
              return (
                <tr key={idx}>
                  {cols.map((c, ci) => (
                    <td key={ci} style={{ whiteSpace: 'nowrap' }}>{c}</td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    )
  }

  return (
    <div>
      {canRenderOriginal && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 8 }}>
          <div className="kbm-seg">
            <button type="button" className={mode === 'original' ? 'active' : ''} onClick={() => setMode('original')}>
              Tệp gốc
            </button>
            <button type="button" className={mode === 'text' ? 'active' : ''} onClick={() => setMode('text')}>
              Văn bản trích xuất
            </button>
          </div>
          {mode === 'original' && blobState.url && (
            <a href={blobState.url} target="_blank" rel="noreferrer" className="kbm-btn xs" style={{ textDecoration: 'none' }}>
              Mở tab mới
            </a>
          )}
        </div>
      )}

      {canRenderOriginal && mode === 'original' ? (
        blobState.loading ? (
          <div className="kbm-empty" style={{ height: typeof height === 'number' ? Math.min(height, 260) : 260, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            Đang tải tệp gốc...
          </div>
        ) : blobState.error ? (
          <div className="kbm-notice err">{blobState.error}</div>
        ) : isPdf && blobState.url ? (
          <iframe
            src={blobState.url}
            title={doc.name}
            style={{
              width: '100%',
              height,
              border: '1px solid var(--kbm-border)',
              borderRadius: 8,
              background: '#ffffff',
              display: 'block',
            }}
          />
        ) : isImg && blobState.url ? (
          <div
            style={{
              border: '1px solid var(--kbm-border)',
              borderRadius: 8,
              padding: 12,
              background: 'var(--kbm-surface-subtle)',
              maxHeight: height,
              overflow: 'auto',
              textAlign: 'center',
            }}
          >
            <img src={blobState.url} alt={doc.name} style={{ maxWidth: '100%', maxHeight: typeof height === 'number' ? height - 28 : '60vh', objectFit: 'contain', borderRadius: 4 }} />
          </div>
        ) : null
      ) : (fmt === 'XLSX' || fmt === 'XLS' || fmt === 'CSV') && renderSpreadsheetText(ver?.content) ? (
        renderSpreadsheetText(ver?.content)
      ) : (
        <div
          style={{
            background: 'var(--kbm-surface-subtle)',
            border: '1px solid var(--kbm-border)',
            borderRadius: 8,
            padding: '15px 16px',
            whiteSpace: 'pre-wrap',
            lineHeight: 1.68,
            fontSize: 13,
            color: 'var(--kbm-text)',
            maxHeight: height,
            overflowY: 'auto',
          }}
        >
          {ver?.content || '(Không có nội dung xem trước)'}
        </div>
      )}
    </div>
  )
}

export function KbmQuickUploadPanel({
  ws,
  visible,
  collapsed,
  batchId,
  uploadingState,
  hasDrawer,
  onToggleCollapse,
  onHide,
  onRetryJob,
  onOpenQueue,
}) {
  if (!visible && !uploadingState) return null
  const myJobs = (ws?.queueJobs || []).filter(
    (j) => ws?.me?.isSystemAdmin || j.createdBy === ws?.me?.username,
  )
  const shownJobs = batchId ? myJobs.filter((j) => j.batchId === batchId) : myJobs.slice(0, 6)
  if (!shownJobs.length && !uploadingState) return null

  const steps = ws?.pipelineSteps || []
  const running = shownJobs.filter((j) => j.status === 'QUEUED' || j.status === 'PROCESSING').length
  const failed = shownJobs.filter((j) => j.status === 'FAILED').length
  const done = shownJobs.filter((j) => j.status === 'COMPLETED').length

  const title = uploadingState
    ? `Đang tải lên ${uploadingState.count} tài liệu (${uploadingState.pct}%)`
    : running > 0
      ? `Đang xử lý ${running}/${shownJobs.length} tài liệu`
      : failed > 0
        ? `Hoàn tất ${done}/${shownJobs.length} · ${failed} lỗi`
        : `Đã hoàn thành ${done} tài liệu`

  return (
    <div className={`kbm-quick-panel ${hasDrawer ? 'has-drawer' : ''}`} role="region" aria-label="Tiến độ tải lên nhanh">
      <div className="kbm-quick-head" onClick={onToggleCollapse}>
        <div style={{ fontSize: 12.8, fontWeight: 600, color: 'var(--kbm-text)' }}>{title}</div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }} onClick={(e) => e.stopPropagation()}>
          <button type="button" className="kbm-btn ghost xs" onClick={onToggleCollapse}>
            {collapsed ? 'Mở rộng' : 'Thu gọn'}
          </button>
          <button type="button" className="kbm-btn ghost xs" onClick={onHide} aria-label="Đóng">
            ✕
          </button>
        </div>
      </div>

      {!collapsed && (
        <>
          {uploadingState && (
            <div style={{ padding: '9px 13px', borderBottom: '1px solid var(--kbm-border)' }}>
              <div className="kbm-progress">
                <div className="kbm-progress-bar" style={{ width: `${uploadingState.pct}%` }} />
              </div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginTop: 4 }}>
                Đang tải lên ({uploadingState.pct}%)...
              </div>
            </div>
          )}
          <div className="kbm-quick-list">
            {shownJobs.map((j) => {
              const step = steps[j.currentStepIndex] || { label: 'Đang xử lý' }
              let statusEl = null
              if (j.status === 'COMPLETED') statusEl = <span className="kbm-badge ok">Hoàn thành</span>
              else if (j.status === 'FAILED') statusEl = <span className="kbm-badge err">Lỗi xử lý</span>
              else if (j.status === 'CANCELLED') statusEl = <span className="kbm-badge neutral">Đã hủy</span>
              else if (j.status === 'QUEUED') statusEl = <span className="kbm-badge neutral">Đang chờ</span>
              else
                statusEl = (
                  <span className="kbm-badge info">
                    Bước {j.currentStepIndex + 1}/12 · {stepLabel(step)}
                  </span>
                )
              return (
                <div key={j.id} className="kbm-quick-row">
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div
                      style={{
                        fontWeight: 500,
                        color: 'var(--kbm-text)',
                        whiteSpace: 'nowrap',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                      }}
                    >
                      {j.fileName}
                    </div>
                    {j.status === 'FAILED' && (
                      <div style={{ fontSize: 12, color: 'var(--kbm-err-text)' }}>
                        {j.errorMessage || 'Lỗi xử lý'}
                      </div>
                    )}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 5, flexShrink: 0 }}>
                    {statusEl}
                    {j.status === 'FAILED' && !j.invalidReason && (
                      <button type="button" className="kbm-btn xs" onClick={() => onRetryJob(j.id)}>
                        Thử lại
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
          <div className="kbm-quick-foot" style={{ justifyContent: 'flex-end' }}>
            <button type="button" className="kbm-btn xs" onClick={onOpenQueue}>
              Hàng đợi đầy đủ →
            </button>
          </div>
        </>
      )}
    </div>
  )
}

export function KbmDrawer({
  ws,
  drawer,
  setDrawer,
  aiScope,
  setAiScope,
  aiMessages,
  setAiMessages,
  selectedDocIds,
  currentFolderId,
  onOpenModal,
  onDownload,
  onAskDoc,
  onRestoreVersion,
  onUnpublish,
  onSetDomains,
  onRetryJob,
  onCancelJob,
  onOpenCitation,
  showToast,
}) {
  const [aiInput, setAiInput] = useState('')
  const [aiBusy, setAiBusy] = useState(false)
  const [scopeInfo, setScopeInfo] = useState({ eligibleCount: 0, excludedReasons: [] })
  const [showExcluded, setShowExcluded] = useState(false)

  useEffect(() => {
    if (drawer?.type !== 'ai') return
    let alive = true
    kbmApi
      .previewRagScope(aiScope)
      .then((res) => {
        if (alive) setScopeInfo(res)
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [drawer?.type, aiScope, ws?.docs?.length])

  if (!drawer || !ws) return null

  if (drawer.type === 'info') {
    const doc = (ws.docs || []).find((d) => d.id === drawer.docId)
    if (!doc) return null
    const tab = drawer.tab || 'info'
    const dispVer = getDisplayVersion(doc)
    const activeVer = getActiveVersion(doc)
    const latestVer = getLatestVersion(doc)
    const ancestors = getFolderAncestors(ws.folders, doc.folderId).reverse()
    const shares = doc.effectiveShares || { all: [], direct: [], inherited: [] }
    const acc = doc.access || {}
    const sp = (ws.spaces || []).find((s) => s.id === doc.spaceId)
    const canUnpublish = !doc.spaceId.startsWith('personal_') && sp?.isManager && activeVer?.publishStatus === 'APPROVED'

    const job = drawer.jobId
      ? (ws.queueJobs || []).find((j) => j.id === drawer.jobId)
      : (ws.queueJobs || []).find((j) => j.docId === doc.id)
    const pipeVer = (job && doc.versions.find((v) => v.id === job.versionId)) || latestVer
    const pipeLog =
      pipeVer?.pipelineLog?.length
        ? pipeVer.pipelineLog
        : (ws.pipelineSteps || []).map((s) => ({ step: s.key, label: s.label, status: 'pending', detail: 'Đang chờ' }))

    return (
      <aside className="kbm-drawer" aria-label="Chi tiết tài liệu">
        <div className="kbm-drawer-head">
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="kbm-drawer-title" title={doc.name}>
              {doc.name}
            </div>
            <div
              style={{
                fontSize: 12,
                color: 'var(--kbm-text-muted)',
                marginTop: 2,
                whiteSpace: 'nowrap',
                overflow: 'hidden',
                textOverflow: 'ellipsis',
              }}
            >
              {getSpaceName(ws.spaces, ws.me.username, doc.spaceId)}
              {ancestors.length ? ` / ${ancestors.map((a) => a.name).join(' / ')}` : ''}
            </div>
          </div>
          <button
            type="button"
            className="kbm-btn ghost sm icon-only"
            onClick={() => setDrawer(null)}
            title="Đóng"
            aria-label="Đóng"
          >
            ✕
          </button>
        </div>

        <div className="kbm-drawer-tabs" role="tablist">
          {[
            ['preview', 'Xem nhanh'],
            ['info', 'Thông tin & Quyền'],
            ['versions', `Phiên bản (${doc.versions.length})`],
            ['pipeline', 'Xử lý AI'],
          ].map(([k, lbl]) => (
            <button
              key={k}
              type="button"
              className={`kbm-drawer-tab ${tab === k ? 'active' : ''}`}
              onClick={() => setDrawer({ ...drawer, tab: k })}
            >
              {lbl}
            </button>
          ))}
        </div>

        <div className="kbm-drawer-body">
          {tab === 'preview' && (
            <>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, flexWrap: 'wrap', marginBottom: 12 }}>
                <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                  <BadgeAi status={dispVer?.aiStatus} />
                  <BadgePublish status={dispVer?.publishStatus} />
                </div>
                <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="kbm-btn sm primary"
                    onClick={() => onOpenModal({ type: 'preview', docId: doc.id, versionId: dispVer?.id })}
                  >
                    Mở toàn màn hình
                  </button>
                  <button type="button" className="kbm-btn sm" onClick={() => onAskDoc(doc)}>
                    Hỏi AI
                  </button>
                  <button type="button" className="kbm-btn sm" onClick={() => onDownload(doc.id, dispVer?.id)}>
                    Tải xuống
                  </button>
                </div>
              </div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginBottom: 8 }}>
                <strong>v{dispVer?.versionNo || 1}</strong> · {fmtDate(dispVer?.effectiveDate)} · {fmtBytes(doc.sizeBytes)}
              </div>
              <KbmFilePreview doc={doc} ver={dispVer} height={480} />
            </>
          )}

          {tab === 'info' && (
            <>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 14 }}>
                <button
                  type="button"
                  className="kbm-btn sm primary"
                  onClick={() => onOpenModal({ type: 'preview', docId: doc.id })}
                >
                  Mở đọc
                </button>
                <button type="button" className="kbm-btn sm" onClick={() => onAskDoc(doc)}>
                  Hỏi AI
                </button>
                {acc.canShare && (
                  <button
                    type="button"
                    className="kbm-btn sm"
                    onClick={() => onOpenModal({ type: 'share', kind: 'doc', id: doc.id })}
                  >
                    Chia sẻ
                  </button>
                )}
                {acc.canEdit && (
                  <button
                    type="button"
                    className="kbm-btn sm"
                    onClick={() => onOpenModal({ type: 'new-version', docId: doc.id })}
                  >
                    Cập nhật v{(latestVer?.versionNo || 1) + 1}
                  </button>
                )}
              </div>

              <div className="kbm-section-title" style={{ marginBottom: 7 }}>
                Trạng thái
              </div>
              <div className="kbm-card" style={{ marginBottom: 14 }}>
                <div className="kbm-card-body" style={{ padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 7, fontSize: 12.4 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: 'var(--kbm-text-muted)' }}>Tải lên</span>
                    <BadgeUpload status={latestVer?.uploadStatus} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: 'var(--kbm-text-muted)' }}>Xử lý AI</span>
                    <BadgeAi status={latestVer?.aiStatus} />
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <span style={{ color: 'var(--kbm-text-muted)' }}>Xuất bản</span>
                    <BadgePublish status={latestVer?.publishStatus} />
                  </div>
                  {activeVer && latestVer && activeVer.id !== latestVer.id && (
                    <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', paddingTop: 6, borderTop: '1px solid var(--kbm-border)' }}>
                      Hiệu lực: <strong>v{activeVer.versionNo}</strong> · Mới nhất: <strong>v{latestVer.versionNo}</strong> ({latestVer.publishStatus === 'PENDING_REVIEW' ? 'Chờ duyệt' : 'chưa hiệu lực'})
                    </div>
                  )}
                </div>
              </div>

              <div className="kbm-section-title" style={{ marginBottom: 7 }}>
                Thông tin
              </div>
              <div className="kbm-meta-list" style={{ marginBottom: 16 }}>
                <div className="kbm-meta-key">Định dạng</div>
                <div className="kbm-meta-val">
                  {doc.format} · {fmtBytes(doc.sizeBytes)}
                </div>
                <div className="kbm-meta-key">Chủ sở hữu</div>
                <div className="kbm-meta-val">{getDisplayName(ws.accounts, doc.owner)}</div>
                <div className="kbm-meta-key">Nguồn</div>
                <div className="kbm-meta-val">{{ Upload: 'Tải lên', Connector: 'Nguồn kết nối' }[doc.source] || doc.source}</div>
                <div className="kbm-meta-key">Hiệu lực</div>
                <div className="kbm-meta-val">
                  {activeVer ? `v${activeVer.versionNo} · ${fmtDate(activeVer.effectiveDate)}` : 'Chưa xuất bản'}
                </div>
                <div className="kbm-meta-key">Dữ liệu cho AI</div>
                <div className="kbm-meta-val">
                  {dispVer?.chunkCount ? `${dispVer.chunkCount.toLocaleString('vi-VN')} đoạn nội dung` : 'Chưa có'}
                </div>
                <div className="kbm-meta-key">Cập nhật</div>
                <div className="kbm-meta-val">{fmtTime(doc.updatedAt)}</div>
              </div>

              {!doc.spaceId.startsWith('personal_') && (
                <DocDomains key={doc.id} doc={doc} canEdit={acc.canEdit} onSave={onSetDomains} />
              )}

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 7 }}>
                <div className="kbm-section-title">Chia sẻ ({shares.all.length})</div>
                {acc.canShare && (
                  <button
                    type="button"
                    className="kbm-btn ghost xs"
                    onClick={() => onOpenModal({ type: 'share', kind: 'doc', id: doc.id })}
                  >
                    Quản lý
                  </button>
                )}
              </div>
              {shares.all.length ? (
                shares.all.map((s, idx) => {
                  const who =
                    s.targetType === 'group'
                      ? (ws.groups || []).find((g) => g.id === s.targetId)?.name || s.targetId
                      : getDisplayName(ws.accounts, s.targetId)
                  return (
                    <div
                      key={idx}
                      style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 0', borderBottom: '1px solid var(--kbm-border)', fontSize: 12.4 }}
                    >
                      <div>
                        <div style={{ fontWeight: 500, color: 'var(--kbm-text)' }}>{who}</div>
                        <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>
                          {s.role === 'edit' ? 'Có thể chỉnh sửa' : 'Có thể xem'}
                          {s.inherited ? ` · Kế thừa từ "${s.fromFolderName}"` : ''}
                        </div>
                      </div>
                    </div>
                  )
                })
              ) : (
                <div style={{ fontSize: 12.2, color: 'var(--kbm-text-muted)', marginBottom: 10 }}>
                  Chưa chia sẻ
                </div>
              )}

              {canUnpublish && (
                <div style={{ marginTop: 16, paddingTop: 12, borderTop: '1px solid var(--kbm-border)' }}>
                  <button type="button" className="kbm-btn danger sm full" onClick={() => onUnpublish(doc.id)}>
                    Ngừng xuất bản
                  </button>
                </div>
              )}
            </>
          )}

          {tab === 'versions' && (
            <>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 6, flexWrap: 'wrap', marginBottom: 12 }}>
                <div style={{ display: 'flex', gap: 6 }}>
                  {doc.versions.length >= 2 && (
                    <button
                      type="button"
                      className="kbm-btn sm"
                      onClick={() => onOpenModal({ type: 'versions', docId: doc.id, tab: 'compare' })}
                    >
                      Đối chiếu song song
                    </button>
                  )}
                  {acc.canEdit && (
                    <button
                      type="button"
                      className="kbm-btn primary sm"
                      onClick={() => onOpenModal({ type: 'new-version', docId: doc.id })}
                    >
                      + Phiên bản mới
                    </button>
                  )}
                </div>
              </div>

              {doc.versions
                .slice()
                .reverse()
                .map((v) => {
                  const isEff = activeVer?.id === v.id
                  return (
                    <div key={v.id} className={`kbm-ver-card ${isEff ? 'effective' : ''}`}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6, marginBottom: 4 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: 13, color: 'var(--kbm-text)' }}>v{v.versionNo}</strong>
                          {isEff ? <span className="kbm-badge ok">Đang hiệu lực</span> : <BadgePublish status={v.publishStatus} />}
                          <BadgeAi status={v.aiStatus} />
                        </div>
                        <span style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>Hiệu lực {fmtDate(v.effectiveDate)}</span>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--kbm-text-body)', marginBottom: 4 }}>{v.changeReason || '—'}</div>
                      <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginBottom: 8 }}>
                        {getDisplayName(ws.accounts, v.createdBy)} · {fmtTime(v.createdAt)} · {v.chunkCount || 0} đoạn
                        {v.restoredFromVersionNo ? ` · Khôi phục từ v${v.restoredFromVersionNo}` : ''}
                      </div>
                      <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                        <button
                          type="button"
                          className="kbm-btn xs"
                          onClick={() => onOpenModal({ type: 'preview', docId: doc.id, versionId: v.id })}
                        >
                          Xem
                        </button>
                        <button type="button" className="kbm-btn xs" onClick={() => onDownload(doc.id, v.id)}>
                          Tải
                        </button>
                        {doc.versions.length >= 2 && activeVer && activeVer.id !== v.id && (
                          <button
                            type="button"
                            className="kbm-btn xs"
                            onClick={() =>
                              onOpenModal({ type: 'versions', docId: doc.id, tab: 'compare', verAId: activeVer.id, verBId: v.id })
                            }
                          >
                            So với v{activeVer.versionNo}
                          </button>
                        )}
                        {acc.canEdit && !isEff && (
                          <button type="button" className="kbm-btn xs" onClick={() => onRestoreVersion(doc.id, v.id)}>
                            Khôi phục thành bản mới
                          </button>
                        )}
                      </div>
                    </div>
                  )
                })}
            </>
          )}

          {tab === 'pipeline' && (
            <>
              {job && (
                <>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap', marginBottom: 10, fontSize: 12 }}>
                    <span style={{ color: 'var(--kbm-text-muted)' }}>
                      Số lần thử lại: <strong>{job.retryCount || 0}</strong>
                    </span>
                    <div style={{ display: 'flex', gap: 6 }}>
                      {job.status === 'FAILED' && !job.invalidReason && (
                        <button type="button" className="kbm-btn xs primary" onClick={() => onRetryJob(job.id)}>
                          Thử lại từ bước lỗi
                        </button>
                      )}
                      {['QUEUED', 'PROCESSING'].includes(job.status) && (
                        <button type="button" className="kbm-btn xs danger" onClick={() => onCancelJob(job.id)}>
                          Hủy tác vụ
                        </button>
                      )}
                    </div>
                  </div>
                  {job.errorMessage && (
                    <div className="kbm-notice err" style={{ marginBottom: 10 }}>
                      <span>
                        <strong>Lỗi:</strong> {stepDetail(job.errorMessage)}
                      </span>
                    </div>
                  )}
                </>
              )}
              <div>
                {pipeLog.map((st, idx) => (
                  <div key={idx} className="kbm-step-row">
                    <div className={`kbm-step-num ${st.status}`}>
                      {st.status === 'done' ? '✓' : st.status === 'failed' ? '!' : st.status === 'skipped' ? '–' : idx + 1}
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>
                        {stepLabel(st)}
                      </div>
                      <div style={{ fontSize: 12, color: st.status === 'failed' ? 'var(--kbm-err-text)' : 'var(--kbm-text-muted)' }}>
                        {stepDetail(st.error || st.detail) || 'Đang chờ'}
                      </div>
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', whiteSpace: 'nowrap' }}>
                      {st.status === 'skipped' ? 'Bỏ qua' : stepDuration(st.durationMs)}
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </aside>
    )
  }

  if (drawer.type === 'ai') {
    const depts = (ws.spaces || []).filter((s) => s.type === 'DEPARTMENT' && s.canAccess)
    const curDoc = drawer.docId ? (ws.docs || []).find((d) => d.id === drawer.docId) : null
    const curFolder = currentFolderId ? (ws.folders || []).find((f) => f.id === currentFolderId) : null
    const selectedCount = selectedDocIds.size

    const scopeOpts = [
      { val: 'all', label: 'Tất cả tài liệu được phép truy cập' },
      { val: 'personal', label: 'Kho của tôi' },
      { val: 'shared_bank', label: 'Kho dùng chung' },
      ...depts.map((d) => ({ val: `dept:${d.id}`, label: `Kho khối · ${d.name}` })),
      ...(curFolder ? [{ val: `folder:${curFolder.id}`, label: `Thư mục hiện tại · ${curFolder.name}` }] : []),
      ...(selectedCount > 0 ? [{ val: 'selected', label: `Tài liệu đang chọn (${selectedCount})` }] : []),
      ...(curDoc ? [{ val: `doc:${curDoc.id}`, label: `Tài liệu · ${curDoc.name}` }] : []),
    ]

    const curScopeVal =
      aiScope.type === 'department'
        ? `dept:${aiScope.spaceId}`
        : aiScope.type === 'folder'
          ? `folder:${aiScope.folderId}`
          : aiScope.type === 'doc'
            ? `doc:${aiScope.docId}`
            : aiScope.type

    const handleScopeChange = (v) => {
      if (v === 'all') setAiScope({ type: 'all', label: 'Tất cả tài liệu được phép truy cập' })
      else if (v === 'personal') setAiScope({ type: 'personal', label: 'Kho của tôi' })
      else if (v === 'shared_bank') setAiScope({ type: 'shared_bank', label: 'Kho dùng chung' })
      else if (v === 'selected')
        setAiScope({ type: 'selected', docIds: Array.from(selectedDocIds), label: `${selectedCount} tài liệu đã chọn` })
      else if (v.startsWith('dept:')) {
        const sid = v.slice(5)
        setAiScope({ type: 'department', spaceId: sid, label: getSpaceName(ws.spaces, ws.me.username, sid) })
      } else if (v.startsWith('folder:')) {
        const fid = v.slice(7)
        const f = (ws.folders || []).find((x) => x.id === fid)
        setAiScope({ type: 'folder', folderId: fid, label: `Thư mục · ${f?.name || fid}` })
      } else if (v.startsWith('doc:')) {
        const did = v.slice(4)
        const d = (ws.docs || []).find((x) => x.id === did)
        setAiScope({ type: 'doc', docId: did, label: d?.name || did })
      }
    }

    const sendQuestion = async (q) => {
      const clean = (q || '').trim()
      if (!clean || aiBusy) return
      setAiInput('')
      setAiMessages((prev) => [...prev, { role: 'user', text: clean }])
      setAiBusy(true)
      try {
        const res = await kbmApi.askAi(clean, aiScope)
        setScopeInfo({ eligibleCount: res.eligibleCount, excludedReasons: res.excludedReasons || [] })
        setAiMessages((prev) => [
          ...prev,
          {
            role: 'bot',
            text: res.answer,
            citations: res.citations || [],
            meta: `${res.eligibleCount} tài liệu`,
          },
        ])
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setAiBusy(false)
      }
    }

    return (
      <aside className="kbm-drawer" aria-label="Hỏi AI theo tri thức">
        <div className="kbm-drawer-head">
          <div className="kbm-drawer-title">Hỏi AI</div>
          <button type="button" className="kbm-btn ghost sm icon-only" onClick={() => setDrawer(null)} aria-label="Đóng">
            ✕
          </button>
        </div>

        <div style={{ padding: '10px 16px', borderBottom: '1px solid var(--kbm-border)', background: 'var(--kbm-surface-subtle)' }}>
          <label className="kbm-label" style={{ marginBottom: 4 }}>
            Phạm vi
          </label>
          <select
            className="kbm-select"
            style={{ width: '100%' }}
            value={curScopeVal}
            onChange={(e) => handleScopeChange(e.target.value)}
          >
            {scopeOpts.map((o) => (
              <option key={o.val} value={o.val}>
                {o.label}
              </option>
            ))}
          </select>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 6, fontSize: 12, color: 'var(--kbm-text-muted)' }}>
            <span>
              <strong style={{ color: 'var(--kbm-text)' }}>{scopeInfo.eligibleCount}</strong> tài liệu khả dụng
            </span>
            {scopeInfo.excludedReasons?.length > 0 && (
              <button type="button" className="kbm-btn ghost xs" onClick={() => setShowExcluded((v) => !v)}>
                {showExcluded ? 'Ẩn' : `Loại trừ ${scopeInfo.excludedReasons.length}`}
              </button>
            )}
          </div>
          {showExcluded && scopeInfo.excludedReasons?.length > 0 && (
            <div style={{ marginTop: 6, padding: '7px 9px', borderRadius: 6, background: 'var(--kbm-surface)', border: '1px solid var(--kbm-border)', fontSize: 12, color: 'var(--kbm-text-muted)', maxHeight: 110, overflowY: 'auto' }}>
              {scopeInfo.excludedReasons.slice(0, 8).map((ex, i) => (
                <div key={i}>
                  • {ex.name} ({ex.reason})
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="kbm-drawer-body">
          {!aiMessages.length ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, paddingTop: 4 }}>
              {[
                'Phí chuyển tiền Napas 24/7 hiện hành?',
                'SLA thẩm định và LTV tối đa vay KHCN?',
              ].map((q) => (
                <button
                  key={q}
                  type="button"
                  className="kbm-btn sm"
                  style={{ justifyContent: 'flex-start', textAlign: 'left', height: 'auto', padding: '7px 10px', whiteSpace: 'normal' }}
                  onClick={() => sendQuestion(q)}
                >
                  {q}
                </button>
              ))}
            </div>
          ) : (
            aiMessages.map((m, idx) => (
              <div key={idx} className={`kbm-ai-msg ${m.role}`}>
                <div style={{ whiteSpace: 'pre-wrap' }}>{renderCited(m.text, m.citations, onOpenCitation, renderAiText)}</div>
                {m.citations?.length > 0 && (
                  <div style={{ marginTop: 8, paddingTop: 7, borderTop: '1px solid var(--kbm-border)' }}>
                    <SourceList citations={m.citations} onOpen={onOpenCitation} />
                  </div>
                )}
              </div>
            ))
          )}
          {aiBusy && <div className="kbm-ai-msg bot">Đang trả lời...</div>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendQuestion(aiInput)
          }}
          style={{ padding: '10px 14px', borderTop: '1px solid var(--kbm-border)', display: 'flex', gap: 8, background: 'var(--kbm-surface-subtle)' }}
        >
          <input
            type="text"
            className="kbm-input"
            value={aiInput}
            onChange={(e) => setAiInput(e.target.value)}
            placeholder="Nhập câu hỏi về tài liệu..."
            autoComplete="off"
          />
          <button type="submit" className="kbm-btn primary" disabled={aiBusy || !aiInput.trim()}>
            Gửi
          </button>
        </form>
      </aside>
    )
  }

  return null
}

function SpaceSelectOptions({ ws, orgOnly = false }) {
  const me = ws.me.username
  const accessible = (ws.spaces || []).filter((s) => s.canAccess)
  return (
    <>
      {!orgOnly && <option value={`personal_${me}`}>Kho của tôi</option>}
      {accessible.map((s) => (
        <option key={s.id} value={s.id}>
          {s.name}
        </option>
      ))}
    </>
  )
}

function FolderSelectOptions({ ws, spaceId }) {
  const folders = (ws.folders || []).filter((f) => !f.deletedAt && f.spaceId === spaceId)
  return (
    <>
      <option value="">(Thư mục gốc của kho)</option>
      {folders.map((f) => (
        <option key={f.id} value={f.id}>
          {getFolderAncestors(ws.folders, f.id)
            .reverse()
            .map((x) => x.name)
            .join(' / ')}
        </option>
      ))}
    </>
  )
}

function KbmDialog({ label, size = '', style, onClose, onPanelClick, children }) {
  const panelRef = useRef(null)
  useDialogAccessibility({ open: true, onClose, containerRef: panelRef })
  return (
    <div className="kbm-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        tabIndex={-1}
        className={`kbm-modal ${size}`}
        style={style}
        onClick={(e) => {
          e.stopPropagation()
          onPanelClick?.()
        }}
      >
        {children}
      </div>
    </div>
  )
}

export function KbmModal({
  ws,
  modal,
  onClose,
  onRefresh,
  onUploadEntries,
  onOpenModal,
  onAskDoc,
  onDownload,
  onRestoreVersion,
  onRetryJob,
  onCancelJob,
  showToast,
}) {
  const [busy, setBusy] = useState(false)
  const [uploadSpace, setUploadSpace] = useState('')
  const [uploadFolder, setUploadFolder] = useState('')
  const [pendingFiles, setPendingFiles] = useState([])
  const [changeReason, setChangeReason] = useState('Cập nhật nội dung phiên bản mới')
  const [effDate, setEffDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [conflictChoices, setConflictChoices] = useState({})
  const [domainCodes, setDomainCodes] = useState([])

  // Generic modal form fields
  const [nameVal, setNameVal] = useState('')
  const [composeTitle, setComposeTitle] = useState('')
  const [composeContent, setComposeContent] = useState('')
  const [shareTargets, setShareTargets] = useState([])
  const [shareSearch, setShareSearch] = useState('')
  const [sharePickerOpen, setSharePickerOpen] = useState(false)
  const [shareRole, setShareRole] = useState('view')
  const [moveSpace, setMoveSpace] = useState('')
  const [moveFolder, setMoveFolder] = useState('')
  const [submitNote, setSubmitNote] = useState('')
  const [previewVerId, setPreviewVerId] = useState('')
  const [verTab, setVerTab] = useState('history')
  const [cmpA, setCmpA] = useState('')
  const [cmpB, setCmpB] = useState('')
  const [newVerFile, setNewVerFile] = useState(null)
  const [newVerContent, setNewVerContent] = useState('')
  const [newVerReason, setNewVerReason] = useState('')
  const [connForm, setConnForm] = useState({ name: '', type: 'SharePoint', endpoint: '', targetSpaceId: 'shared_bank', schedule: 'Hàng ngày lúc 22:00' })

  useEffect(() => {
    if (!modal || !ws) return
    setBusy(false)
    const defSpace = modal.targetSpaceId || `personal_${ws.me.username}`
    if (modal.type === 'upload') {
      setUploadSpace(defSpace)
      setUploadFolder(modal.targetFolderId || '')
      setPendingFiles(modal.pendingFiles || [])
      setDomainCodes([])
      setChangeReason('Cập nhật nội dung phiên bản mới')
      setEffDate(new Date().toISOString().slice(0, 10))
    } else if (modal.type === 'conflict') {
      setConflictChoices({})
      setChangeReason(modal.changeReason || 'Cập nhật nội dung phiên bản mới')
      setEffDate(new Date().toISOString().slice(0, 10))
    } else if (modal.type === 'compose') {
      setUploadSpace(defSpace)
      setUploadFolder(modal.targetFolderId || '')
      setComposeTitle('')
      setComposeContent('')
      setDomainCodes([])
    } else if (modal.type === 'new-folder' || modal.type === 'rename') {
      setNameVal(modal.initialName || '')
    } else if (modal.type === 'share') {
      setShareTargets([])
      setShareSearch('')
      setSharePickerOpen(false)
      setShareRole('view')
    } else if (modal.type === 'move' || modal.type === 'submit-org') {
      setMoveSpace(modal.targetSpaceId || 'shared_bank')
      setMoveFolder(modal.targetFolderId || '')
      setSubmitNote('')
    } else if (modal.type === 'preview') {
      setPreviewVerId(modal.versionId || '')
    } else if (modal.type === 'versions') {
      const doc = (ws.docs || []).find((d) => d.id === modal.docId)
      setVerTab(modal.tab || 'history')
      setCmpA(modal.verAId || (doc?.versions?.length >= 2 ? doc.versions[doc.versions.length - 2].id : doc?.versions?.[0]?.id || ''))
      setCmpB(modal.verBId || doc?.versions?.[doc.versions.length - 1]?.id || '')
    } else if (modal.type === 'new-version') {
      const doc = (ws.docs || []).find((d) => d.id === modal.docId)
      const latest = getLatestVersion(doc)
      setNewVerFile(null)
      setNewVerContent(latest?.content || '')
      setNewVerReason('')
      setEffDate(new Date().toISOString().slice(0, 10))
    } else if (modal.type === 'resubmit') {
      const rev = (ws.reviews || []).find((r) => r.id === modal.reviewId)
      const doc = rev ? (ws.docs || []).find((d) => d.id === rev.docId) : null
      const ver = doc?.versions?.find((v) => v.id === rev?.versionId)
      setNewVerContent(ver?.content || '')
      setNewVerReason('Đã bổ sung đầy đủ theo yêu cầu kiểm duyệt')
    } else if (modal.type === 'add-connector') {
      setConnForm({ name: '', type: 'SharePoint', endpoint: '', targetSpaceId: 'shared_bank', schedule: 'Hàng ngày lúc 22:00' })
    }
  }, [modal])

  if (!modal || !ws) return null

  const findExistingDoc = (name, spId, fldId) =>
    (ws.docs || []).find(
      (d) =>
        !d.deletedAt &&
        d.spaceId === spId &&
        (d.folderId || '') === (fldId || '') &&
        d.name.toLowerCase() === String(name || '').toLowerCase(),
    )

  // 0. SAME-NAME CONFLICT RESOLUTION MODAL
  if (modal.type === 'conflict') {
    const colliding = modal.entries
      .map((entry, idx) => ({
        idx,
        entry,
        existing: !entry.relativeFolder ? findExistingDoc(entry.name, modal.targetSpaceId, modal.targetFolderId) : null,
      }))
      .filter((x) => x.existing)

    const allChosen = colliding.every((c) => conflictChoices[c.idx] === 'version' || conflictChoices[c.idx] === 'new')
    const anyVersion = colliding.some((c) => conflictChoices[c.idx] === 'version')

    const handleConfirmConflict = async () => {
      setBusy(true)
      try {
        if (modal.isCompose) {
          const choice = conflictChoices[0] || 'new'
          await kbmApi.composeDoc({
            title: modal.entries[0].name,
            spaceId: modal.targetSpaceId,
            folderId: modal.targetFolderId || null,
            content: modal.entries[0].content,
            dupAction: choice,
            changeReason,
            effectiveDate: effDate,
            domainCodes: modal.domainCodes,
          })
          showToast('Đã lưu tài liệu và đưa vào hàng đợi xử lý AI.')
          onClose()
          await onRefresh()
        } else {
          const prepared = modal.entries.map((entry, idx) => ({
            ...entry,
            dupAction: conflictChoices[idx] || '',
          }))
          await onUploadEntries(prepared, modal.targetSpaceId, modal.targetFolderId, { changeReason, effectiveDate: effDate })
          onClose()
        }
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    return (
      <KbmDialog label="Tài liệu trùng tên" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div>
              <div className="kbm-modal-title">Tài liệu trùng tên ({colliding.length})</div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                {getSpaceName(ws.spaces, ws.me.username, modal.targetSpaceId)}
              </div>
            </div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <div className="kbm-modal-body">
            {colliding.length > 1 && (
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6, marginBottom: 10 }}>
                <button
                  type="button"
                  className="kbm-btn xs"
                  onClick={() => {
                    const next = {}
                    colliding.forEach((c) => (next[c.idx] = 'version'))
                    setConflictChoices(next)
                  }}
                >
                  Tất cả: Bản mới
                </button>
                <button
                  type="button"
                  className="kbm-btn xs"
                  onClick={() => {
                    const next = {}
                    colliding.forEach((c) => (next[c.idx] = 'new'))
                    setConflictChoices(next)
                  }}
                >
                  Tất cả: Tạo mới
                </button>
              </div>
            )}

            {colliding.map((c) => {
              const latestNo = getLatestVersion(c.existing)?.versionNo || 1
              const val = conflictChoices[c.idx] || ''
              return (
                <div key={c.idx} className="kbm-conflict-row">
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                    <strong style={{ color: 'var(--kbm-text)', fontSize: 13 }}>{c.entry.name}</strong>
                    <span className="kbm-badge neutral">v{latestNo}</span>
                  </div>
                  <div className="kbm-conflict-opts">
                    <label className={`kbm-radio-card ${val === 'version' ? 'selected' : ''}`}>
                      <input
                        type="radio"
                        name={`cf_${c.idx}`}
                        checked={val === 'version'}
                        onChange={() => setConflictChoices((p) => ({ ...p, [c.idx]: 'version' }))}
                      />
                      <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>Cập nhật phiên bản mới (v{latestNo + 1})</div>
                    </label>
                    <label className={`kbm-radio-card ${val === 'new' ? 'selected' : ''}`}>
                      <input
                        type="radio"
                        name={`cf_${c.idx}`}
                        checked={val === 'new'}
                        onChange={() => setConflictChoices((p) => ({ ...p, [c.idx]: 'new' }))}
                      />
                      <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>Tạo tài liệu mới</div>
                    </label>
                  </div>
                </div>
              )
            })}

            {anyVersion && (
              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 10, marginTop: 12 }}>
                <div>
                  <label className="kbm-label">Lý do cập nhật phiên bản</label>
                  <input className="kbm-input" value={changeReason} onChange={(e) => setChangeReason(e.target.value)} />
                </div>
                <div>
                  <label className="kbm-label">Ngày hiệu lực</label>
                  <input type="date" className="kbm-input" value={effDate} onChange={(e) => setEffDate(e.target.value)} />
                </div>
              </div>
            )}
          </div>
          <div className="kbm-modal-foot">
            <button type="button" className="kbm-btn" onClick={onClose}>
              Hủy
            </button>
            <button type="button" className="kbm-btn primary" disabled={!allChosen || busy} onClick={handleConfirmConflict}>
              {busy ? 'Đang gửi...' : `Xác nhận & Đưa vào hàng đợi (${modal.entries.length})`}
            </button>
          </div>
      </KbmDialog>
    )
  }

  // 1. UPLOAD MODAL
  if (modal.type === 'upload') {
    const isOrg = !uploadSpace.startsWith('personal_')
    const hasUnresolvedDup = pendingFiles.some((f) => {
      const ex = !f.relativeFolder ? findExistingDoc(f.name, uploadSpace, uploadFolder) : null
      return ex && !f.dupAction
    })
    const anyVersionUpdate = pendingFiles.some((f) => {
      const ex = !f.relativeFolder ? findExistingDoc(f.name, uploadSpace, uploadFolder) : null
      return ex && f.dupAction === 'version'
    })

    const addFileList = (fileList, isFolderMode) => {
      const added = Array.from(fileList || []).map((file) => {
        let relFolder = ''
        if (isFolderMode && file.webkitRelativePath) {
          const parts = file.webkitRelativePath.split('/')
          parts.pop()
          relFolder = parts.join('/')
        }
        return { name: file.name, sizeBytes: file.size, file, relativeFolder: relFolder, dupAction: '' }
      })
      setPendingFiles((prev) => [...prev, ...added])
    }

    const handleConfirmUpload = async () => {
      setBusy(true)
      try {
        await onUploadEntries(pendingFiles, uploadSpace, uploadFolder, { changeReason, effectiveDate: effDate, domainCodes: isOrg ? domainCodes : [] })
        onClose()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    return (
      <KbmDialog label="Tải lên tài liệu" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">{modal.mode === 'folder' ? 'Tải lên cả thư mục' : 'Tải lên tài liệu'}</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <div className="kbm-modal-body">
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12 }}>
              <div>
                <label className="kbm-label">Kho đích</label>
                <select
                  className="kbm-select"
                  style={{ width: '100%' }}
                  value={uploadSpace}
                  onChange={(e) => {
                    setUploadSpace(e.target.value)
                    setUploadFolder('')
                  }}
                >
                  <SpaceSelectOptions ws={ws} />
                </select>
              </div>
              <div>
                <label className="kbm-label">Thư mục đích</label>
                <select className="kbm-select" style={{ width: '100%' }} value={uploadFolder} onChange={(e) => setUploadFolder(e.target.value)}>
                  <FolderSelectOptions ws={ws} spaceId={uploadSpace} />
                </select>
              </div>
            </div>

            {isOrg && <DomainField value={domainCodes} onChange={setDomainCodes} />}

            <div className="kbm-dropzone">
              <div style={{ fontWeight: 600, color: 'var(--kbm-text)', marginBottom: 4 }}>Chọn tệp hoặc thư mục</div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginBottom: 11 }}>
                PDF, DOCX, XLSX, CSV, TXT, MD, PNG, JPG (tối đa 50 MB)
              </div>
              <div style={{ display: 'flex', justifyContent: 'center', gap: 7, flexWrap: 'wrap' }}>
                <label className="kbm-btn primary sm" style={{ cursor: 'pointer' }}>
                  Chọn tệp
                  <input type="file" multiple style={{ display: 'none' }} onChange={(e) => addFileList(e.target.files, false)} />
                </label>
                <label className="kbm-btn sm" style={{ cursor: 'pointer' }}>
                  Chọn thư mục
                  <input type="file" webkitdirectory="" directory="" multiple style={{ display: 'none' }} onChange={(e) => addFileList(e.target.files, true)} />
                </label>
              </div>
            </div>

            {pendingFiles.length > 0 && (
              <div style={{ marginTop: 14 }}>
                <div style={{ fontSize: 12.2, fontWeight: 600, color: 'var(--kbm-text)', marginBottom: 7 }}>
                  Tệp đã chọn ({pendingFiles.length})
                </div>
                <div className="kbm-table-wrap">
                  <table className="kbm-table">
                    <thead>
                      <tr>
                        <th>Tên tệp</th>
                        <th>Dung lượng</th>
                        <th>Trùng tên</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {pendingFiles.map((f, idx) => {
                        const existing = !f.relativeFolder ? findExistingDoc(f.name, uploadSpace, uploadFolder) : null
                        return (
                          <tr key={idx}>
                            <td>
                              <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>{f.name}</div>
                              {f.relativeFolder && <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>{f.relativeFolder}</div>}
                            </td>
                            <td style={{ whiteSpace: 'nowrap' }}>{fmtBytes(f.sizeBytes)}</td>
                            <td>
                              {existing ? (
                                <>
                                  <div style={{ fontSize: 12, color: 'var(--kbm-warn-text)', marginBottom: 4 }}>
                                    Đã có &quot;{existing.name}&quot; (v{getLatestVersion(existing)?.versionNo})
                                  </div>
                                  <select
                                    className="kbm-select"
                                    style={{ height: 28, fontSize: 12 }}
                                    value={f.dupAction}
                                    onChange={(e) =>
                                      setPendingFiles((prev) => prev.map((it, i) => (i === idx ? { ...it, dupAction: e.target.value } : it)))
                                    }
                                  >
                                    <option value="">— Chọn cách xử lý —</option>
                                    <option value="version">Cập nhật phiên bản v{(getLatestVersion(existing)?.versionNo || 1) + 1}</option>
                                    <option value="new">Tạo tài liệu mới (giữ cả hai)</option>
                                  </select>
                                </>
                              ) : (
                                <span style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>Tạo tài liệu mới</span>
                              )}
                            </td>
                            <td style={{ textAlign: 'right' }}>
                              <button
                                type="button"
                                className="kbm-btn ghost xs"
                                onClick={() => setPendingFiles((prev) => prev.filter((_, i) => i !== idx))}
                              >
                                ✕
                              </button>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>

                {anyVersionUpdate && (
                  <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 10, marginTop: 12 }}>
                    <div>
                      <label className="kbm-label">Lý do cập nhật phiên bản</label>
                      <input className="kbm-input" value={changeReason} onChange={(e) => setChangeReason(e.target.value)} />
                    </div>
                    <div>
                      <label className="kbm-label">Ngày hiệu lực</label>
                      <input type="date" className="kbm-input" value={effDate} onChange={(e) => setEffDate(e.target.value)} />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
          <div className="kbm-modal-foot">
            {hasUnresolvedDup && (
              <span style={{ fontSize: 12, color: 'var(--kbm-warn-text)', marginRight: 'auto' }}>
                Vui lòng chọn cách xử lý cho tệp trùng tên trước khi tải lên.
              </span>
            )}
            <button type="button" className="kbm-btn" onClick={onClose}>
              Hủy
            </button>
            <button type="button" className="kbm-btn primary" disabled={!pendingFiles.length || hasUnresolvedDup || busy} onClick={handleConfirmUpload}>
              {busy ? 'Đang tải lên...' : `Bắt đầu tải lên (${pendingFiles.length})`}
            </button>
          </div>
      </KbmDialog>
    )
  }

  // 2. COMPOSE MODAL
  if (modal.type === 'compose') {
    const isOrg = !uploadSpace.startsWith('personal_')
    const composeDomains = isOrg ? domainCodes : []
    const handleComposeSubmit = async (e) => {
      e.preventDefault()
      let title = composeTitle.trim()
      if (!title) return
      if (!/\.[a-z0-9]+$/i.test(title)) title += '.md'
      const existing = findExistingDoc(title, uploadSpace, uploadFolder)
      if (existing) {
        onOpenModal({
          type: 'conflict',
          isCompose: true,
          targetSpaceId: uploadSpace,
          targetFolderId: uploadFolder,
          entries: [{ name: title, content: composeContent }],
          domainCodes: composeDomains,
        })
        return
      }
      setBusy(true)
      try {
        await kbmApi.composeDoc({ title, spaceId: uploadSpace, folderId: uploadFolder || null, content: composeContent, domainCodes: composeDomains })
        showToast(`Đã tạo "${title}" và đưa vào hàng đợi xử lý AI.`)
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    return (
      <KbmDialog label="Tự soạn tài liệu mới" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">Tự soạn tài liệu mới</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleComposeSubmit}>
            <div className="kbm-modal-body">
              <div className="kbm-field">
                <label className="kbm-label">Tên tài liệu</label>
                <input
                  className="kbm-input"
                  required
                  value={composeTitle}
                  onChange={(e) => setComposeTitle(e.target.value)}
                  placeholder="VD: Kinh nghiệm xử lý hồ sơ vay mua nhà.md"
                />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }} className="kbm-field">
                <div>
                  <label className="kbm-label">Kho lưu trữ</label>
                  <select
                    className="kbm-select"
                    style={{ width: '100%' }}
                    value={uploadSpace}
                    onChange={(e) => {
                      setUploadSpace(e.target.value)
                      setUploadFolder('')
                    }}
                  >
                    <SpaceSelectOptions ws={ws} />
                  </select>
                </div>
                <div>
                  <label className="kbm-label">Thư mục đích</label>
                  <select className="kbm-select" style={{ width: '100%' }} value={uploadFolder} onChange={(e) => setUploadFolder(e.target.value)}>
                    <FolderSelectOptions ws={ws} spaceId={uploadSpace} />
                  </select>
                </div>
              </div>
              {isOrg && <DomainField value={domainCodes} onChange={setDomainCodes} />}
              <div className="kbm-field">
                <label className="kbm-label">Nội dung tài liệu</label>
                <textarea
                  className="kbm-textarea"
                  style={{ minHeight: 200 }}
                  required
                  value={composeContent}
                  onChange={(e) => setComposeContent(e.target.value)}
                  placeholder="Nhập nội dung quy trình, ghi chú hoặc kinh nghiệm nghiệp vụ..."
                />
              </div>
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy}>
                {busy ? 'Đang lưu...' : 'Lưu & Xử lý AI'}
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  // 3. CREATE FOLDER / RENAME
  if (modal.type === 'new-folder' || modal.type === 'rename') {
    const isRename = modal.type === 'rename'
    const handleSubmit = async (e) => {
      e.preventDefault()
      setBusy(true)
      try {
        if (isRename) {
          await kbmApi.renameItem(modal.id, modal.kind === 'folder', nameVal)
          showToast('Đã đổi tên.')
        } else {
          await kbmApi.createFolder(nameVal, modal.spaceId, modal.parentId || null)
          showToast(`Đã tạo thư mục "${nameVal}".`)
        }
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }
    return (
      <KbmDialog label={isRename ? 'Đổi tên' : 'Tạo thư mục mới'} onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">{isRename ? 'Đổi tên' : 'Tạo thư mục mới'}</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleSubmit}>
            <div className="kbm-modal-body">
              <div className="kbm-field">
                <label className="kbm-label">{isRename ? 'Tên mới' : 'Tên thư mục'}</label>
                <input className="kbm-input" required autoFocus value={nameVal} onChange={(e) => setNameVal(e.target.value)} />
              </div>
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy}>
                {isRename ? 'Lưu thay đổi' : 'Tạo thư mục'}
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  // 4. SHARE MODAL (Multi-recipient)
  if (modal.type === 'share') {
    const isFolder = modal.kind === 'folder'
    const item = isFolder ? (ws.folders || []).find((f) => f.id === modal.id) : (ws.docs || []).find((d) => d.id === modal.id)
    if (!item) return null
    const shares = item.effectiveShares || { direct: [], inherited: [] }
    const accounts = (ws.accounts || []).filter((a) => a.username !== item.owner)
    const groups = ws.groups || []

    const q = shareSearch.trim().toLowerCase()
    const filteredAccounts = q
      ? accounts.filter((a) => `${a.display_name} ${a.username} ${a.title || ''}`.toLowerCase().includes(q))
      : accounts
    const filteredGroups = q
      ? groups.filter((g) => `${g.name} ${g.id}`.toLowerCase().includes(q))
      : groups

    const selectedKeys = new Set(shareTargets.map((t) => `${t.targetType}:${t.targetId}`))
    const toggleTarget = (targetType, targetId, label) => {
      const key = `${targetType}:${targetId}`
      setShareTargets((prev) =>
        prev.some((t) => `${t.targetType}:${t.targetId}` === key)
          ? prev.filter((t) => `${t.targetType}:${t.targetId}` !== key)
          : [...prev, { targetType, targetId, label }],
      )
    }

    const handleAddShares = async (e) => {
      e.preventDefault()
      if (!shareTargets.length) return
      setBusy(true)
      try {
        await kbmApi.addShares(
          item.id,
          isFolder,
          shareTargets.map(({ targetType, targetId }) => ({ targetType, targetId })),
          shareRole,
        )
        const cnt = shareTargets.length
        setShareTargets([])
        setShareSearch('')
        setSharePickerOpen(false)
        showToast(`Đã chia sẻ cho ${cnt} đối tượng.`)
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    const handleChangeRole = async (tType, tId, nextRole) => {
      try {
        await kbmApi.addShare(item.id, isFolder, tType, tId, nextRole)
        showToast('Đã cập nhật quyền.')
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      }
    }

    const handleRevoke = async (tType, tId) => {
      try {
        await kbmApi.revokeShare(item.id, isFolder, tType, tId)
        showToast('Đã thu hồi quyền.')
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      }
    }

    return (
      <KbmDialog label="Chia sẻ tài liệu" style={{ width: 620, overflow: 'visible' }} onPanelClick={() => setSharePickerOpen(false)} onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">Chia sẻ · {item.name}</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <div className="kbm-modal-body" style={{ overflow: 'visible' }}>
            {isFolder && (
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginBottom: 10 }}>
                Kế thừa cho tệp và thư mục con.
              </div>
            )}

            <form onSubmit={handleAddShares} style={{ display: 'flex', gap: 8, marginBottom: 14, alignItems: 'flex-start', flexWrap: 'nowrap' }}>
              <div className="kbm-multi-picker" onClick={(e) => e.stopPropagation()}>
                <div className="kbm-multi-box" onClick={() => setSharePickerOpen(true)}>
                  {shareTargets.map((t) => (
                    <span key={`${t.targetType}:${t.targetId}`} className="kbm-chip">
                      <span>{t.label}</span>
                      <button
                        type="button"
                        aria-label={`Bỏ ${t.label}`}
                        onClick={(e) => {
                          e.stopPropagation()
                          toggleTarget(t.targetType, t.targetId, t.label)
                        }}
                      >
                        ✕
                      </button>
                    </span>
                  ))}
                  <input
                    className="kbm-multi-input"
                    value={shareSearch}
                    onFocus={() => setSharePickerOpen(true)}
                    onChange={(e) => {
                      setShareSearch(e.target.value)
                      setSharePickerOpen(true)
                    }}
                    placeholder={shareTargets.length ? 'Thêm người hoặc nhóm...' : 'Chọn nhiều nhân viên hoặc nhóm...'}
                  />
                </div>

                {sharePickerOpen && (
                  <div className="kbm-picker-menu">
                    {filteredAccounts.length > 0 && (
                      <>
                        <div className="kbm-picker-group">Nhân viên</div>
                        {filteredAccounts.map((a) => {
                          const key = `user:${a.username}`
                          const checked = selectedKeys.has(key)
                          return (
                            <button
                              key={key}
                              type="button"
                              className={`kbm-picker-opt ${checked ? 'checked' : ''}`}
                              onClick={() => toggleTarget('user', a.username, a.display_name)}
                            >
                              <input type="checkbox" checked={checked} readOnly tabIndex={-1} />
                              <span style={{ flex: 1, fontWeight: 500, color: 'var(--kbm-text)' }}>{a.display_name}</span>
                              <span style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>{a.title}</span>
                            </button>
                          )
                        })}
                      </>
                    )}
                    {filteredGroups.length > 0 && (
                      <>
                        <div className="kbm-picker-group">Nhóm</div>
                        {filteredGroups.map((g) => {
                          const key = `group:${g.id}`
                          const checked = selectedKeys.has(key)
                          return (
                            <button
                              key={key}
                              type="button"
                              className={`kbm-picker-opt ${checked ? 'checked' : ''}`}
                              onClick={() => toggleTarget('group', g.id, g.name)}
                            >
                              <input type="checkbox" checked={checked} readOnly tabIndex={-1} />
                              <span style={{ flex: 1, fontWeight: 500, color: 'var(--kbm-text)' }}>{g.name}</span>
                              <span style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>{g.members.length} người</span>
                            </button>
                          )
                        })}
                      </>
                    )}
                    {!filteredAccounts.length && !filteredGroups.length && (
                      <div style={{ padding: '10px 12px', fontSize: 12, color: 'var(--kbm-text-muted)' }}>Không tìm thấy kết quả.</div>
                    )}
                  </div>
                )}
              </div>

              <select className="kbm-select" style={{ height: 34, flexShrink: 0 }} value={shareRole} onChange={(e) => setShareRole(e.target.value)}>
                <option value="view">Có thể xem</option>
                <option value="edit">Có thể chỉnh sửa</option>
              </select>
              <button type="submit" className="kbm-btn primary" style={{ height: 34, flexShrink: 0 }} disabled={busy || !shareTargets.length}>
                {shareTargets.length > 1 ? `Chia sẻ (${shareTargets.length})` : 'Chia sẻ'}
              </button>
            </form>

            <div className="kbm-section-title" style={{ marginBottom: 7 }}>
              Người có quyền truy cập
            </div>
            <div style={{ border: '1px solid var(--kbm-border)', borderRadius: 8, overflow: 'hidden', maxHeight: 240, overflowY: 'auto' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '8px 12px', borderBottom: '1px solid var(--kbm-border)', fontSize: 12.4 }}>
                <strong>{getDisplayName(ws.accounts, item.owner)}</strong>
                <span className="kbm-badge neutral">Chủ sở hữu</span>
              </div>
              {shares.direct.map((s, idx) => {
                const who =
                  s.targetType === 'group'
                    ? (ws.groups || []).find((g) => g.id === s.targetId)?.name || s.targetId
                    : getDisplayName(ws.accounts, s.targetId)
                return (
                  <div key={idx} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, padding: '7px 12px', borderBottom: '1px solid var(--kbm-border)', fontSize: 12.4 }}>
                    <strong style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{who}</strong>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
                      <select
                        className="kbm-select"
                        style={{ height: 26, fontSize: 12 }}
                        value={s.role}
                        onChange={(e) => handleChangeRole(s.targetType, s.targetId, e.target.value)}
                      >
                        <option value="view">Xem</option>
                        <option value="edit">Chỉnh sửa</option>
                      </select>
                      <button type="button" className="kbm-btn danger xs" onClick={() => handleRevoke(s.targetType, s.targetId)}>
                        Gỡ
                      </button>
                    </div>
                  </div>
                )
              })}
              {shares.inherited.map((s, idx) => {
                const who =
                  s.targetType === 'group'
                    ? (ws.groups || []).find((g) => g.id === s.targetId)?.name || s.targetId
                    : getDisplayName(ws.accounts, s.targetId)
                return (
                  <div key={`inh_${idx}`} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '7px 12px', borderBottom: '1px solid var(--kbm-border)', fontSize: 12.4, background: 'var(--kbm-surface-subtle)' }}>
                    <div>
                      <strong>{who}</strong>
                      <span style={{ color: 'var(--kbm-text-muted)' }}>
                        {' '}
                        · {s.role === 'edit' ? 'Chỉnh sửa' : 'Xem'} · Từ &quot;{s.fromFolderName}&quot;
                      </span>
                    </div>
                    <span className="kbm-badge neutral">Kế thừa</span>
                  </div>
                )
              })}
            </div>
          </div>
          <div className="kbm-modal-foot">
            <button type="button" className="kbm-btn primary" onClick={onClose}>
              Xong
            </button>
          </div>
      </KbmDialog>
    )
  }

  // 5. MOVE OR SUBMIT TO ORG VAULT
  if (modal.type === 'move' || modal.type === 'submit-org') {
    const isSubmit = modal.type === 'submit-org'
    const isFolder = modal.kind === 'folder'
    const item = isFolder ? (ws.folders || []).find((f) => f.id === modal.id) : (ws.docs || []).find((d) => d.id === modal.id)
    if (!item) return null
    const moveWarning =
      !isSubmit && item.spaceId !== moveSpace
        ? item.spaceId.startsWith('personal_') && !moveSpace.startsWith('personal_')
          ? { blocked: true, msg: 'Không thể di chuyển trực tiếp từ Kho của tôi vào kho tổ chức. Hãy dùng "Gửi vào kho tổ chức" để qua kiểm duyệt.' }
          : !moveSpace.startsWith('personal_') && !(ws.spaces || []).find((s) => s.id === moveSpace)?.isManager
            ? { blocked: true, msg: 'Chỉ Quản lý của kho đích mới được chuyển thẳng vào kho này. Hãy nhờ quản trị viên, hoặc sao chép tài liệu về Kho của tôi rồi gửi vào kho tổ chức để kiểm duyệt.' }
            : { blocked: false, msg: 'Di chuyển sang kho khác sẽ áp dụng quyền truy cập của kho đích.' }
        : null

    const handleSubmit = async (e) => {
      e.preventDefault()
      setBusy(true)
      try {
        if (isSubmit) {
          const res = await kbmApi.submitToOrg(item.id, isFolder, moveSpace, moveFolder || null, submitNote)
          showToast(`Đã gửi ${res.count} tài liệu vào ${getSpaceName(ws.spaces, ws.me.username, moveSpace)} để kiểm duyệt.`)
        } else {
          await kbmApi.moveItem(item.id, isFolder, moveSpace, moveFolder || null)
          showToast('Đã di chuyển.')
        }
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    return (
      <KbmDialog label={isSubmit ? 'Gửi vào kho tổ chức' : 'Di chuyển'} onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">
              {isSubmit ? 'Gửi vào kho tổ chức (Kiểm duyệt)' : 'Di chuyển'} · {item.name}
            </div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleSubmit}>
            <div className="kbm-modal-body">
              <div className="kbm-field">
                <label className="kbm-label">Kho đích</label>
                <select
                  className="kbm-select"
                  style={{ width: '100%' }}
                  value={moveSpace}
                  onChange={(e) => {
                    setMoveSpace(e.target.value)
                    setMoveFolder('')
                  }}
                >
                  <SpaceSelectOptions ws={ws} orgOnly={isSubmit} />
                </select>
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Thư mục đích</label>
                <select className="kbm-select" style={{ width: '100%' }} value={moveFolder} onChange={(e) => setMoveFolder(e.target.value)}>
                  <FolderSelectOptions ws={ws} spaceId={moveSpace} />
                </select>
              </div>
              {isSubmit && (
                <div className="kbm-field">
                  <label className="kbm-label">Ghi chú gửi người kiểm duyệt</label>
                  <textarea className="kbm-textarea" style={{ minHeight: 80 }} value={submitNote} onChange={(e) => setSubmitNote(e.target.value)} placeholder="Nêu mục đích áp dụng hoặc điểm mới của tài liệu..." />
                </div>
              )}
              {moveWarning && <div className={`kbm-notice ${moveWarning.blocked ? 'err' : 'warn'}`}>{moveWarning.msg}</div>}
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy || moveWarning?.blocked}>
                {isSubmit ? 'Gửi kiểm duyệt' : 'Xác nhận di chuyển'}
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  // 6. SPACIOUS DOCUMENT READER MODAL (820px)
  if (modal.type === 'preview') {
    const doc = (ws.docs || []).find((d) => d.id === modal.docId)
    if (!doc) return null
    const activeVer = getActiveVersion(doc)
    const ver = (previewVerId ? doc.versions.find((v) => v.id === previewVerId) : null) || getDisplayVersion(doc)
    const acc = doc.access || {}

    const isVisualFile = Boolean(ver?.hasOriginalFile && ['PDF', 'PNG', 'JPG', 'JPEG', 'WEBP'].includes(String(doc.format || '').toUpperCase()))

    return (
      <KbmDialog label="Xem trước tài liệu" size={isVisualFile ? 'xl' : 'wide'} onClose={onClose}>
          <div className="kbm-modal-head">
            <div style={{ minWidth: 0, flex: 1 }}>
              <div className="kbm-modal-title">{doc.name}</div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                {getSpaceName(ws.spaces, ws.me.username, doc.spaceId)} · v{ver?.versionNo || 1} · {fmtDate(ver?.effectiveDate)}
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
              <select className="kbm-select" style={{ height: 29 }} value={ver?.id || ''} onChange={(e) => setPreviewVerId(e.target.value)}>
                {doc.versions
                  .slice()
                  .reverse()
                  .map((v) => (
                    <option key={v.id} value={v.id}>
                      v{v.versionNo}
                      {activeVer?.id === v.id ? ' (Hiệu lực)' : ''}
                    </option>
                  ))}
              </select>
              <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
                ✕
              </button>
            </div>
          </div>
          <div className="kbm-modal-body">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
              <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                <BadgeUpload status={ver?.uploadStatus} />
                <BadgeAi status={ver?.aiStatus} />
                <BadgePublish status={ver?.publishStatus} />
              </div>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <button type="button" className="kbm-btn sm" onClick={() => onDownload(doc.id, ver?.id)}>
                  Tải xuống
                </button>
                <button type="button" className="kbm-btn sm" onClick={() => onOpenModal({ type: 'versions', docId: doc.id, tab: 'history' })}>
                  Phiên bản ({doc.versions.length})
                </button>
                {acc.canEdit && (
                  <button type="button" className="kbm-btn sm" onClick={() => onOpenModal({ type: 'new-version', docId: doc.id })}>
                    Cập nhật bản mới
                  </button>
                )}
                <button
                  type="button"
                  className="kbm-btn sm primary"
                  onClick={() => {
                    onClose()
                    onAskDoc(doc)
                  }}
                >
                  Hỏi AI
                </button>
              </div>
            </div>

            <KbmFilePreview doc={doc} ver={ver} height="68vh" />
          </div>
      </KbmDialog>
    )
  }

  // 7. VERSION HISTORY & SIDE-BY-SIDE COMPARISON MODAL (1040px)
  if (modal.type === 'versions') {
    const doc = (ws.docs || []).find((d) => d.id === modal.docId)
    if (!doc) return null
    const activeVer = getActiveVersion(doc)
    const acc = doc.access || {}

    return (
      <KbmDialog label="Phiên bản tài liệu" size="xl" onClose={onClose}>
          <div className="kbm-modal-head">
            <div>
              <div className="kbm-modal-title">Phiên bản · {doc.name}</div>
              <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                {doc.versions.length} phiên bản
              </div>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              {acc.canEdit && (
                <button type="button" className="kbm-btn primary sm" onClick={() => onOpenModal({ type: 'new-version', docId: doc.id })}>
                  + Phiên bản mới
                </button>
              )}
              <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
                ✕
              </button>
            </div>
          </div>
          <div className="kbm-modal-body">
            <div className="kbm-tabs-bar">
              <div className="kbm-tabs">
                <button type="button" className={`kbm-tab ${verTab === 'history' ? 'active' : ''}`} onClick={() => setVerTab('history')}>
                  Lịch sử phiên bản ({doc.versions.length})
                </button>
                <button
                  type="button"
                  className={`kbm-tab ${verTab === 'compare' ? 'active' : ''}`}
                  disabled={doc.versions.length < 2}
                  onClick={() => setVerTab('compare')}
                >
                  Đối chiếu song song
                </button>
              </div>
            </div>

            {verTab === 'history' ? (
              <div className="kbm-table-wrap">
                <div className="kbm-table-scroll">
                  <table className="kbm-table">
                    <thead>
                      <tr>
                        <th>Phiên bản</th>
                        <th>Người cập nhật</th>
                        <th>Lý do thay đổi</th>
                        <th>Hiệu lực</th>
                        <th>Trạng thái</th>
                        <th>Số đoạn</th>
                        <th style={{ textAlign: 'right' }}>Thao tác</th>
                      </tr>
                    </thead>
                    <tbody>
                      {doc.versions
                        .slice()
                        .reverse()
                        .map((v) => {
                          const isEff = activeVer?.id === v.id
                          return (
                            <tr key={v.id}>
                              <td>
                                <strong>v{v.versionNo}</strong>
                                {isEff && (
                                  <div style={{ marginTop: 3 }}>
                                    <span className="kbm-badge ok">Hiệu lực</span>
                                  </div>
                                )}
                                {v.restoredFromVersionNo && (
                                  <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)', marginTop: 2 }}>
                                    Từ v{v.restoredFromVersionNo}
                                  </div>
                                )}
                              </td>
                              <td>
                                <div style={{ fontWeight: 500, color: 'var(--kbm-text)' }}>{getDisplayName(ws.accounts, v.createdBy)}</div>
                                <div style={{ fontSize: 12, color: 'var(--kbm-text-muted)' }}>{fmtTime(v.createdAt)}</div>
                              </td>
                              <td style={{ maxWidth: 240 }}>{v.changeReason || '—'}</td>
                              <td style={{ whiteSpace: 'nowrap' }}>{fmtDate(v.effectiveDate)}</td>
                              <td>
                                <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                                  <BadgeAi status={v.aiStatus} />
                                  <BadgePublish status={v.publishStatus} />
                                </div>
                              </td>
                              <td style={{ whiteSpace: 'nowrap', fontSize: 12 }}>{v.chunkCount || 0}</td>
                              <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                                <button type="button" className="kbm-btn xs" onClick={() => onOpenModal({ type: 'preview', docId: doc.id, versionId: v.id })}>
                                  Xem
                                </button>{' '}
                                <button type="button" className="kbm-btn xs" onClick={() => onDownload(doc.id, v.id)}>
                                  Tải
                                </button>{' '}
                                {doc.versions.length >= 2 && activeVer && activeVer.id !== v.id && (
                                  <>
                                    <button
                                      type="button"
                                      className="kbm-btn xs"
                                      onClick={() => {
                                        setCmpA(activeVer.id)
                                        setCmpB(v.id)
                                        setVerTab('compare')
                                      }}
                                    >
                                      So v{activeVer.versionNo}
                                    </button>{' '}
                                  </>
                                )}
                                {acc.canEdit && !isEff && (
                                  <button type="button" className="kbm-btn xs" onClick={() => onRestoreVersion(doc.id, v.id)}>
                                    Khôi phục
                                  </button>
                                )}
                              </td>
                            </tr>
                          )
                        })}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <>
                <div style={{ display: 'flex', alignItems: 'flex-end', gap: 10, flexWrap: 'wrap', marginBottom: 12 }}>
                  <div>
                    <label className="kbm-label">Phiên bản gốc (Trái)</label>
                    <select className="kbm-select" value={cmpA} onChange={(e) => setCmpA(e.target.value)}>
                      {doc.versions.map((v) => (
                        <option key={v.id} value={v.id}>
                          v{v.versionNo} · {fmtDate(v.effectiveDate)} · {publishLabel(v.publishStatus)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div style={{ paddingBottom: 7, color: 'var(--kbm-text-muted)' }}>→</div>
                  <div>
                    <label className="kbm-label">Phiên bản đối chiếu (Phải)</label>
                    <select className="kbm-select" value={cmpB} onChange={(e) => setCmpB(e.target.value)}>
                      {doc.versions.map((v) => (
                        <option key={v.id} value={v.id}>
                          v{v.versionNo} · {fmtDate(v.effectiveDate)} · {publishLabel(v.publishStatus)}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
                <SideBySideDiffView docId={doc.id} verAId={cmpA} verBId={cmpB} />
              </>
            )}
          </div>
      </KbmDialog>
    )
  }

  // 8. NEW VERSION MODAL
  if (modal.type === 'new-version') {
    const doc = (ws.docs || []).find((d) => d.id === modal.docId)
    if (!doc) return null
    const latest = getLatestVersion(doc)
    const isOrg = !doc.spaceId.startsWith('personal_')
    const handleNewVer = async (e) => {
      e.preventDefault()
      setBusy(true)
      try {
        await kbmApi.createNewVersion(doc.id, { content: newVerContent, changeReason: newVerReason, effectiveDate: effDate, file: newVerFile })
        showToast(`Đã tạo phiên bản v${(latest?.versionNo || 1) + 1} và đưa vào hàng đợi xử lý.`)
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }

    return (
      <KbmDialog label="Cập nhật phiên bản" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">
              Cập nhật phiên bản v{(latest?.versionNo || 1) + 1} · {doc.name}
            </div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleNewVer}>
            <div className="kbm-modal-body">
              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 12 }} className="kbm-field">
                <div>
                  <label className="kbm-label">Lý do thay đổi</label>
                  <input className="kbm-input" required value={newVerReason} onChange={(e) => setNewVerReason(e.target.value)} placeholder="VD: Cập nhật hạn mức và biểu phí Q4..." />
                </div>
                <div>
                  <label className="kbm-label">Ngày hiệu lực</label>
                  <input type="date" className="kbm-input" value={effDate} onChange={(e) => setEffDate(e.target.value)} />
                </div>
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Tải tệp phiên bản mới (tùy chọn) hoặc sửa trực tiếp nội dung</label>
                <input
                  type="file"
                  className="kbm-input"
                  style={{ padding: '5px 8px' }}
                  onChange={(e) => setNewVerFile(e.target.files?.[0] || null)}
                />
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Nội dung phiên bản mới</label>
                <textarea className="kbm-textarea" style={{ minHeight: 200 }} required={!newVerFile} value={newVerContent} onChange={(e) => setNewVerContent(e.target.value)} />
              </div>
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy}>
                Tạo v{(latest?.versionNo || 1) + 1} & Đưa vào hàng đợi
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  // 9. PIPELINE MODAL (Fallback when job has no attached doc)
  if (modal.type === 'pipeline') {
    const job = (ws.queueJobs || []).find((j) => j.id === modal.jobId)
    if (!job) return null
    const log = (ws.pipelineSteps || []).map((s, idx) => ({
      label: stepLabel(s),
      status: idx < job.currentStepIndex ? 'done' : idx === job.currentStepIndex && job.status === 'FAILED' ? 'failed' : 'pending',
      detail: idx === job.currentStepIndex && job.status === 'FAILED' ? job.errorMessage : '',
    }))
    return (
      <KbmDialog label="Chi tiết xử lý tài liệu" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">Chi tiết xử lý · {job.fileName}</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <div className="kbm-modal-body">
            {job.errorMessage && <div className="kbm-notice err">{stepDetail(job.errorMessage)}</div>}
            {log.map((st, idx) => (
              <div key={idx} className="kbm-step-row">
                <div className={`kbm-step-num ${st.status}`}>{st.status === 'done' ? '✓' : st.status === 'failed' ? '!' : idx + 1}</div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontWeight: 600, color: 'var(--kbm-text)' }}>
                    {st.label}
                  </div>
                  <div style={{ fontSize: 12, color: st.status === 'failed' ? 'var(--kbm-err-text)' : 'var(--kbm-text-muted)' }}>
                    {stepDetail(st.detail) || (st.status === 'done' ? 'Hoàn tất' : 'Đang chờ')}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="kbm-modal-foot">
            {job.status === 'FAILED' && !job.invalidReason && (
              <button type="button" className="kbm-btn primary" onClick={() => onRetryJob(job.id)}>
                Thử lại từ bước lỗi
              </button>
            )}
            {['QUEUED', 'PROCESSING'].includes(job.status) && (
              <button type="button" className="kbm-btn danger" onClick={() => onCancelJob(job.id)}>
                Hủy tác vụ
              </button>
            )}
            <button type="button" className="kbm-btn" onClick={onClose}>
              Đóng
            </button>
          </div>
      </KbmDialog>
    )
  }

  // 10. RESUBMIT RETURNED DOC
  if (modal.type === 'resubmit') {
    const rev = (ws.reviews || []).find((r) => r.id === modal.reviewId)
    const doc = rev ? (ws.docs || []).find((d) => d.id === rev.docId) : null
    if (!rev || !doc) return null
    const handleResubmit = async (e) => {
      e.preventDefault()
      setBusy(true)
      try {
        await kbmApi.resubmitReview(rev.id, newVerContent, newVerReason)
        showToast('Đã gửi lại phiên bản chỉnh sửa để kiểm duyệt.')
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }
    return (
      <KbmDialog label="Chỉnh sửa và gửi duyệt lại" size="wide" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">Chỉnh sửa & Gửi duyệt lại · {doc.name}</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleResubmit}>
            <div className="kbm-modal-body">
              <div className="kbm-notice warn" style={{ marginBottom: 12 }}>
                <span>
                  <strong>Phản hồi từ {getDisplayName(ws.accounts, rev.reviewedBy)}:</strong> {rev.decisionReason}
                </span>
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Ghi chú đã chỉnh sửa</label>
                <input className="kbm-input" required value={newVerReason} onChange={(e) => setNewVerReason(e.target.value)} />
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Nội dung tài liệu (tạo phiên bản mới v{doc.versions.length + 1})</label>
                <textarea className="kbm-textarea" style={{ minHeight: 200 }} required value={newVerContent} onChange={(e) => setNewVerContent(e.target.value)} />
              </div>
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy}>
                Gửi kiểm duyệt lại
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  // 11. ADD CONNECTOR MODAL
  if (modal.type === 'add-connector') {
    const handleAddConn = async (e) => {
      e.preventDefault()
      setBusy(true)
      try {
        await kbmApi.addConnector(connForm)
        showToast('Đã thêm nguồn kết nối mới.')
        onClose()
        await onRefresh()
      } catch (err) {
        showToast(err.message, 'error')
      } finally {
        setBusy(false)
      }
    }
    return (
      <KbmDialog label="Thêm nguồn kết nối" onClose={onClose}>
          <div className="kbm-modal-head">
            <div className="kbm-modal-title">Thêm nguồn kết nối</div>
            <button type="button" className="kbm-btn ghost sm icon-only" onClick={onClose} aria-label="Đóng">
              ✕
            </button>
          </div>
          <form onSubmit={handleAddConn}>
            <div className="kbm-modal-body">
              <div className="kbm-field">
                <label className="kbm-label">Tên nguồn kết nối</label>
                <input className="kbm-input" required value={connForm.name} onChange={(e) => setConnForm({ ...connForm, name: e.target.value })} placeholder="VD: SharePoint · Quy trình Thẻ" />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }} className="kbm-field">
                <div>
                  <label className="kbm-label">Loại kết nối</label>
                  <select className="kbm-select" style={{ width: '100%' }} value={connForm.type} onChange={(e) => setConnForm({ ...connForm, type: e.target.value })}>
                    <option value="SharePoint">SharePoint</option>
                    <option value="File Server">Máy chủ tệp nội bộ</option>
                    <option value="Google Drive">Google Drive</option>
                    <option value="REST API / Portal">Cổng thông tin nội bộ</option>
                  </select>
                </div>
                <div>
                  <label className="kbm-label">Lịch đồng bộ</label>
                  <select className="kbm-select" style={{ width: '100%' }} value={connForm.schedule} onChange={(e) => setConnForm({ ...connForm, schedule: e.target.value })}>
                    <option value="Mỗi 6 giờ">Mỗi 6 giờ</option>
                    <option value="Hàng ngày lúc 22:00">Hàng ngày lúc 22:00</option>
                    <option value="Theo sự kiện (Event Bus)">Khi có thay đổi</option>
                  </select>
                </div>
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Đường dẫn</label>
                <input className="kbm-input" required value={connForm.endpoint} onChange={(e) => setConnForm({ ...connForm, endpoint: e.target.value })} placeholder="/VAB/KhoiKHCN/TheTinDung" />
              </div>
              <div className="kbm-field">
                <label className="kbm-label">Kho đích</label>
                <select className="kbm-select" style={{ width: '100%' }} value={connForm.targetSpaceId} onChange={(e) => setConnForm({ ...connForm, targetSpaceId: e.target.value })}>
                  <SpaceSelectOptions ws={ws} orgOnly />
                </select>
              </div>
            </div>
            <div className="kbm-modal-foot">
              <button type="button" className="kbm-btn" onClick={onClose}>
                Hủy
              </button>
              <button type="submit" className="kbm-btn primary" disabled={busy}>
                Lưu nguồn kết nối
              </button>
            </div>
          </form>
      </KbmDialog>
    )
  }

  return null
}
