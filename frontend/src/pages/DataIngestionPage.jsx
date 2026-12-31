import DocumentContribution from '../components/DocumentContribution'
import { Database, Upload, ChevronRight, RefreshCw, HardDrive, Server } from 'lucide-react'
import React, { useState } from 'react'
import { Panel, Table, Tabs, useResource, date } from '../components/Operations'
import { Select } from '../components/VabSelect'

const base = '/kb/ingestion/'
const SOURCE_META = {
  FILE_SERVER: { label: 'File Server', cls: 'sync', Icon: Server },
  UPLOAD: { label: 'Tải thủ công', cls: 'upload', Icon: Upload },
  DRIVE_IMPORT: { label: 'Google Drive', cls: 'drive', Icon: HardDrive },
  REINDEX: { label: 'Lập chỉ mục lại', cls: 'reindex', Icon: RefreshCw },
}
const DONE_STATUSES = [
  'ACTIVE',
  'DONE',
  'COMPLETED',
  'SUCCESS',
  'DUPLICATE',
  'ARCHIVED',
  'SUPERSEDED',
]
const JOB_STATUS_META = {
  ACTIVE: { label: 'Đã xuất bản', cls: 'good' },
  DONE: { label: 'Thành công', cls: 'good' },
  COMPLETED: { label: 'Thành công', cls: 'good' },
  SUCCESS: { label: 'Thành công', cls: 'good' },
  IN_REVIEW: { label: 'Chờ kiểm duyệt', cls: 'warn' },
  DRAFT: { label: 'Nháp', cls: 'warn' },
  PROCESSING: { label: 'Đang xử lý', cls: 'warn' },
  QUEUED: { label: 'Trong hàng đợi', cls: 'warn' },
  PENDING: { label: 'Trong hàng đợi', cls: 'warn' },
  DUPLICATE: { label: 'Trùng lặp', cls: 'warn' },
  REJECTED: { label: 'Bị từ chối', cls: 'bad' },
  ARCHIVED: { label: 'Lưu trữ', cls: 'muted' },
  SUPERSEDED: { label: 'Đã thay thế', cls: 'muted' },
  FAILED: { label: 'Thất bại', cls: 'bad' },
  ERROR: { label: 'Thất bại', cls: 'bad' },
}

function formatDateTimeCell(raw) {
  if (!raw) return <span className="ops-muted">—</span>
  const d = new Date(raw)
  if (Number.isNaN(d.getTime())) return <span className="ing-nowrap">{String(raw)}</span>
  const day = d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })
  const time = d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  return (
    <span className="ing-time">
      <strong>{day}</strong>
      <span>{time}</span>
    </span>
  )
}

function renderBreakableName(name) {
  const parts = String(name || '').split('_')
  return parts.map((part, idx) => (
    <React.Fragment key={idx}>
      {idx > 0 && (
        <>
          _<wbr />
        </>
      )}
      {part}
    </React.Fragment>
  ))
}

function FileBadge({ filename }) {
  if (!filename) return <span className="ops-muted">—</span>
  const extMatch = String(filename).match(/\.([a-zA-Z0-9]{2,5})$/)
  const ext = extMatch ? extMatch[1].toUpperCase() : 'FILE'
  return (
    <div className="ing-file" title={filename}>
      <span className="ing-ext">{ext}</span>
      <span className="ing-filename">{renderBreakableName(filename)}</span>
    </div>
  )
}

function SourceBadge({ source, runId }) {
  const meta = SOURCE_META[source] || SOURCE_META.UPLOAD
  const Icon = meta.Icon
  return (
    <span className="ing-source">
      <Icon size={13} aria-hidden="true" />
      <span>{runId ? `${meta.label} #${runId}` : meta.label}</span>
    </span>
  )
}

function StatusPill({ status }) {
  const st = JOB_STATUS_META[status] || { label: status, cls: 'muted' }
  return (
    <span className="ing-status">
      <span className={`ing-dot ${st.cls}`} aria-hidden="true" />
      {st.label}
    </span>
  )
}

export default function DataIngestionPage({ openReview, showToast }) {
  const [tab, set] = useState(0)
  const [jobQuery, setJobQuery] = useState('')
  const [jobStatus, setJobStatus] = useState('ALL')
  const [runQuery, setRunQuery] = useState('')
  const [expandedErrors, setExpandedErrors] = useState({})
  const [fsDraft, setFsDraft] = useState(null)
  const [uploading, upload] = useState(false)

  const runs = useResource(base + 'runs')
  const jobsSummary = useResource(base + 'jobs')
  const documents = useResource('/kb/documents')

  const connection = useResource('/kb/ingestion/sources')
  const pipeline = useResource('/kb/ingestion/pipeline')
  const r = [connection, jobsSummary, pipeline, runs][tab]
  const connected = connection.data?.some((x) => x.source === 'File Server' && x.connected)
  const config = fsDraft || pipeline.data
  const reload = () => {
    runs.reload()
    jobsSummary.reload()
    documents.reload()
    connection.reload()
    pipeline.reload()
  }

  const pending = documents.data?.documents?.filter((d) => d.status === 'IN_REVIEW').length
  const allJobs = Array.isArray(jobsSummary.data) ? jobsSummary.data : []
  const runningJobs = allJobs.filter((x) => ['PROCESSING', 'QUEUED', 'PENDING'].includes(x.status)).length
  const failedJobs = allJobs.filter((x) => ['FAILED', 'ERROR'].includes(x.status)).length
  const reviewJobs = allJobs.filter((x) => x.status === 'IN_REVIEW').length
  const doneJobs = allJobs.filter((x) => DONE_STATUSES.includes(x.status)).length
  const allRuns = Array.isArray(runs.data) ? runs.data : []
  const lastSyncRun = allRuns.find((x) => !x.source || x.source === 'FILE_SERVER') || null

  const filteredJobs = allJobs.filter((x) => {
    if (jobStatus === 'FAILED' && !['FAILED', 'ERROR'].includes(x.status)) return false
    if (jobStatus === 'IN_REVIEW' && x.status !== 'IN_REVIEW') return false
    if (jobStatus === 'DONE' && !DONE_STATUSES.includes(x.status)) return false
    if (jobStatus === 'RUNNING' && !['PROCESSING', 'QUEUED', 'PENDING'].includes(x.status)) return false
    if (jobQuery.trim()) {
      const src = SOURCE_META[x.source]?.label || x.source || ''
      const hay = `${x.filename || ''} ${x.run_id || ''} ${x.doc_id || ''} ${x.error || ''} ${src}`.toLowerCase()
      if (!hay.includes(jobQuery.trim().toLowerCase())) return false
    }
    return true
  })

  const filteredRuns = allRuns.filter((x) => {
    if (!runQuery.trim()) return true
    const src = SOURCE_META[x.source]?.label || x.source || ''
    const hay = `${x.filename || ''} ${x.actor || ''} ${x.id || ''} ${src}`.toLowerCase()
    return hay.includes(runQuery.trim().toLowerCase())
  })

  const toggleError = (id) =>
    setExpandedErrors((prev) => ({ ...prev, [id]: !prev[id] }))

  return (
    <>
      <div className="v4-bar pills">
        <Tabs
          labels={[
            'Nguồn dữ liệu',
            `Hàng đợi xử lý · ${runningJobs} đang chạy · ${failedJobs} lỗi`,
            'Cấu hình Pipeline',
            'Nhật ký',
          ]}
          value={tab}
          onChange={set}
        />
        <button type="button" onClick={openReview}>
          Kiểm duyệt {pending != null ? '(' + pending + ')' : ''}
          <ChevronRight size={15} />
        </button>
      </div>
      <Panel
        resource={{ ...r, reload }}
        tools={
          <>
            <h2 className="ops-title">
              <Database size={18} />
              {['Nguồn dữ liệu', 'Hàng đợi xử lý', 'Cấu hình Pipeline', 'Lịch sử đồng bộ'][tab]}
            </h2>
            {tab === 0 && (
              <button className="save" onClick={() => upload(true)}>
                <Upload size={15} />
                Tải tài liệu
              </button>
            )}
            {tab === 1 && (
              <>
                <input
                  type="search"
                  className="ing-search"
                  placeholder="Tìm tệp, nguồn, #tài liệu, lỗi…"
                  value={jobQuery}
                  onChange={(e) => setJobQuery(e.target.value)}
                />
                <Select
                  aria-label="Lọc trạng thái xử lý"
                  value={jobStatus}
                  onChange={(e) => setJobStatus(e.target.value)}
                >
                  <option value="ALL">Mọi trạng thái ({allJobs.length})</option>
                  <option value="RUNNING">Đang xử lý ({runningJobs})</option>
                  <option value="IN_REVIEW">Chờ kiểm duyệt ({reviewJobs})</option>
                  <option value="DONE">Thành công ({doneJobs})</option>
                  <option value="FAILED">Thất bại ({failedJobs})</option>
                </Select>
                <button type="button" className="save" onClick={() => upload(true)}>
                  <Upload size={14} /> Tải tài liệu
                </button>
              </>
            )}
            {tab === 3 && (
              <>
                <input
                  type="search"
                  className="ing-search"
                  placeholder="Tìm tệp, người chạy, nguồn…"
                  value={runQuery}
                  onChange={(e) => setRunQuery(e.target.value)}
                />
                <button type="button" className="save" onClick={() => upload(true)}>
                  <Upload size={14} /> Tải tài liệu
                </button>
              </>
            )}
          </>
        }
      >
        {tab === 0 && (
          <div className="p-5 text-sm">
            {connected ? (
              <div className="flex gap-3 flex-wrap items-center">
                <div className="mr-auto">
                  <b>File Server</b>
                  <p>
                    {!pipeline.data
                      ? 'Đang tải lịch…'
                      : pipeline.data.enabled
                        ? 'Mỗi ' + pipeline.data.minutes + ' phút'
                        : 'Đã tắt · Bật trong Cấu hình'}
                  </p>
                </div>
                <div className="mr-auto">
                  <b>Lần chạy gần nhất</b>
                  <p>
                    {lastSyncRun
                      ? date(lastSyncRun.created_at) + ' · ' + lastSyncRun.files + ' tệp'
                      : 'Chưa đồng bộ'}
                  </p>
                </div>
                <button onClick={() => set(2)}>Cấu hình</button>
                <button
                  disabled={runs.busy || !pipeline.data?.enabled}
                  onClick={async () => {
                    if (await runs.act(base + 'runs')) {
                      jobsSummary.reload()
                      set(1)
                    }
                  }}
                >
                  Đồng bộ ngay
                </button>
              </div>
            ) : (
              <p>Chưa có nguồn tự động được kết nối. Bạn có thể tải tài liệu trực tiếp.</p>
            )}
          </div>
        )}
        {tab === 2 && config && (
          <form
            className="ing-form"
            onSubmit={async (e) => {
              e.preventDefault()
              const { minutes, enabled, mode } = config
              if (await pipeline.act(base + 'pipeline', 'PUT', { minutes, enabled, mode })) {
                setFsDraft(null)
                showToast?.('Đã lưu cấu hình')
              }
            }}
          >
            <label>
              Chiến lược chia đoạn
              <Select value={config.mode} onChange={(e) => setFsDraft({ ...config, mode: e.target.value })}>
                <option value="HYBRID">Theo cấu trúc</option>
                <option value="FIXED">Độ dài cố định</option>
              </Select>
            </label>
            <label>
              Chu kỳ đồng bộ (phút)
              <input
                type="number"
                min="5"
                max="10080"
                required
                value={config.minutes}
                onChange={(e) => setFsDraft({ ...config, minutes: Number(e.target.value) })}
              />
            </label>
            <label className="col-span-full">
              <span>
                <input
                  type="checkbox"
                  checked={!!config.enabled}
                  disabled={!connected && !config.enabled}
                  onChange={(e) => setFsDraft({ ...config, enabled: e.target.checked })}
                />{' '}
                Đồng bộ định kỳ File Server {!connected && '· Chưa kết nối'}
              </span>
            </label>
            <div className="kb-line col-span-full">
              <button className="save" disabled={!fsDraft || pipeline.busy}>
                Lưu cấu hình
              </button>
              <button type="button" onClick={() => setFsDraft(null)}>
                Hoàn tác
              </button>
            </div>
          </form>
        )}
        {tab === 0 && (runs.error || pipeline.error) && <p role="alert">{runs.error || pipeline.error}</p>}
        {tab === 1 && (
          <>
            <div className="ing-summary" role="group" aria-label="Bộ lọc nhanh trạng thái hàng đợi">
              <button
                type="button"
                className="ing-pill"
                aria-pressed={jobStatus === 'ALL'}
                onClick={() => setJobStatus('ALL')}
              >
                <span>Tất cả</span>
                <b>{allJobs.length}</b>
              </button>
              <button
                type="button"
                className="ing-pill"
                aria-pressed={jobStatus === 'RUNNING'}
                onClick={() => setJobStatus('RUNNING')}
              >
                <span className="ing-dot warn" aria-hidden="true" />
                <span>Đang chạy</span>
                <b>{runningJobs}</b>
              </button>
              <button
                type="button"
                className="ing-pill"
                aria-pressed={jobStatus === 'IN_REVIEW'}
                onClick={() => setJobStatus('IN_REVIEW')}
              >
                <span className="ing-dot warn" aria-hidden="true" />
                <span>Chờ kiểm duyệt</span>
                <b>{reviewJobs}</b>
              </button>
              <button
                type="button"
                className="ing-pill"
                aria-pressed={jobStatus === 'DONE'}
                onClick={() => setJobStatus('DONE')}
              >
                <span className="ing-dot good" aria-hidden="true" />
                <span>Thành công</span>
                <b>{doneJobs}</b>
              </button>
              <button
                type="button"
                className="ing-pill"
                aria-pressed={jobStatus === 'FAILED'}
                onClick={() => setJobStatus('FAILED')}
              >
                <span className="ing-dot bad" aria-hidden="true" />
                <span>Thất bại</span>
                <b>{failedJobs}</b>
              </button>
            </div>
            <div className="ing-table-wrap">
              <Table
                rows={filteredJobs}
                columns={{
                  'Nguồn / Lần chạy': (x) => <SourceBadge source={x.source} runId={x.run_id} />,
                  Tệp: (x) => <FileBadge filename={x.filename} />,
                  'Tài liệu': (x) =>
                    x.doc_id ? <span className="ing-doc-id">#{x.doc_id}</span> : <span className="ops-muted">—</span>,
                  'Trạng thái': (x) => <StatusPill status={x.status} />,
                  Lỗi: (x) => {
                    if (!x.error) return <span className="ops-muted">—</span>
                    const isOpen = !!expandedErrors[x.id]
                    const isLong = String(x.error).length > 72
                    return (
                      <div className="ing-error-box">
                        <span className={`ing-error-text ${isOpen ? 'is-expanded' : ''}`}>
                          {x.error}
                        </span>
                        {isLong && (
                          <button
                            type="button"
                            className="ing-link-btn"
                            onClick={() => toggleError(x.id)}
                          >
                            {isOpen ? 'Thu gọn' : 'Xem chi tiết'}
                          </button>
                        )}
                      </div>
                    )
                  },
                  'Cập nhật': (x) => formatDateTimeCell(x.updated_at),
                  'Thao tác': (x) =>
                    x.status === 'FAILED' && x.retryable !== false ? (
                      <button
                        type="button"
                        className="ing-action-btn"
                        onClick={async () => {
                          if (await r.act(base + 'jobs/' + x.id + '/retry')) {
                            jobsSummary.reload()
                            showToast?.(`Đã đưa tệp ${x.filename} vào chạy lại`)
                          }
                        }}
                      >
                        Thử lại
                      </button>
                    ) : x.status === 'IN_REVIEW' ? (
                      <button
                        type="button"
                        className="ing-action-btn"
                        onClick={openReview}
                      >
                        Kiểm duyệt
                        <ChevronRight size={13} />
                      </button>
                    ) : (
                      <span className="ops-muted">—</span>
                    ),
                }}
              />
            </div>
          </>
        )}
        {tab === 3 && (
          <>
            <div className="ing-summary">
              <span className="ops-muted">
                Hiển thị <strong>{filteredRuns.length}</strong> / {allRuns.length} lượt ghi nhận
              </span>
              <span className="ops-muted">·</span>
              <span className="ops-muted">
                <strong>{allRuns.reduce((acc, x) => acc + (x.files || 0), 0)}</strong> tệp đã xử lý
              </span>
              <span className="ops-muted">·</span>
              <span className="ops-muted">
                <strong>{allRuns.reduce((acc, x) => acc + (x.pending || 0), 0)}</strong> hồ sơ chờ duyệt
              </span>
            </div>
            <div className="ing-table-wrap">
              <Table
                rows={filteredRuns}
                columns={{
                  'Mã chạy': (x) => (
                    <span className="ing-doc-id">
                      {x.id > 0 ? `#${x.id}` : `J#${Math.abs(x.id)}`}
                    </span>
                  ),
                  Nguồn: (x) => <SourceBadge source={x.source} />,
                  Tệp: (x) =>
                    x.filename ? (
                      <FileBadge filename={x.filename} />
                    ) : (
                      <span className="ops-muted">Đồng bộ hàng loạt</span>
                    ),
                  'Người chạy': (x) => <span className="ing-nowrap">{x.actor || '—'}</span>,
                  'Thời gian': (x) => formatDateTimeCell(x.created_at),
                  'Số tệp': (x) => <strong className="ing-nowrap">{x.files ?? 0}</strong>,
                  'Chờ duyệt': (x) => (
                    <span className="ing-status">
                      <span
                        className={`ing-dot ${(x.pending || 0) > 0 ? 'warn' : 'good'}`}
                        aria-hidden="true"
                      />
                      {x.pending ?? 0} hồ sơ
                    </span>
                  ),
                }}
              />
            </div>
          </>
        )}
      </Panel>
      {uploading && (
        <DocumentContribution
          close={() => upload(false)}
          submitted={() => {
            upload(false)
            documents.reload()
            jobsSummary.reload()
            openReview()
          }}
        />
      )}
    </>
  )
}
